#!/bin/bash
# Ventana AWS de la EFT: ejecutar en AWS CloudShell (us-east-1) con el laboratorio iniciado.
#   bash eft_window.sh start    → enciende la EC2, recrea el endpoint y actualiza la EC2 a la versión EFT
#   bash eft_window.sh status   → estado de la EC2, del endpoint y de la última actualización
#   bash eft_window.sh stop     → elimina el endpoint (deja de cobrar) y detiene la EC2
# Solo toca recursos con la etiqueta Project=ep3-preflop. No borra modelo, configuración, S3 ni datos.
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
NAME=ep3-preflop

instance_id() {
  aws ec2 describe-instances --filters "Name=tag:Project,Values=$NAME" "Name=instance-state-name,Values=pending,running,stopping,stopped" \
    --query 'Reservations[0].Instances[0].InstanceId' --output text
}

endpoint_status() {
  aws sagemaker describe-endpoint --endpoint-name "$NAME" --query EndpointStatus --output text 2>/dev/null || echo "NoExiste"
}

start() {
  ID=$(instance_id); echo "EC2: $ID"
  aws ec2 start-instances --instance-ids "$ID" >/dev/null
  if [ "$(endpoint_status)" = "NoExiste" ]; then
    echo "Recreando endpoint $NAME desde su configuración guardada..."
    aws sagemaker create-endpoint --endpoint-name "$NAME" --endpoint-config-name "$NAME" >/dev/null
  fi
  aws ec2 wait instance-running --instance-ids "$ID"
  echo "Esperando que SSM vea la instancia..."
  for _ in $(seq 1 30); do
    [ "$(aws ssm describe-instance-information --filters "Key=InstanceIds,Values=$ID" --query 'length(InstanceInformationList)' --output text)" = "1" ] && break
    sleep 10
  done
  echo "Actualizando la EC2 a la versión EFT (git pull + Prometheus/Grafana)..."
  CMD=$(aws ssm send-command --instance-ids "$ID" --document-name AWS-RunShellScript --timeout-seconds 1800 \
    --comment "EFT upgrade" \
    --parameters 'commands=["set -e","cd /opt/ep3-preflop/source","git fetch --quiet origin main","git checkout --force --quiet origin/main","bash infra/upgrade_monitoring.sh"]' \
    --query Command.CommandId --output text)
  echo "Comando SSM: $CMD (tarda ~5-10 min). Consulta con: bash eft_window.sh status"
  echo "Esperando endpoint InService..."
  aws sagemaker wait endpoint-in-service --endpoint-name "$NAME"
  register_scaling
  echo "Listo. Revisa https://54.162.150.183/health/ready y https://54.162.150.183/grafana/"
}

register_scaling() {
  RES="endpoint/$NAME/variant/main"
  aws application-autoscaling register-scalable-target --service-namespace sagemaker --resource-id "$RES" \
    --scalable-dimension sagemaker:variant:DesiredInstanceCount --min-capacity 1 --max-capacity 2
  aws application-autoscaling put-scaling-policy --policy-name "$NAME" --service-namespace sagemaker --resource-id "$RES" \
    --scalable-dimension sagemaker:variant:DesiredInstanceCount --policy-type TargetTrackingScaling \
    --target-tracking-scaling-policy-configuration '{"TargetValue":60,"PredefinedMetricSpecification":{"PredefinedMetricType":"SageMakerVariantInvocationsPerInstance"},"ScaleOutCooldown":60,"ScaleInCooldown":60}' >/dev/null
  echo "Auto-scaling 1-2 registrado."
}

status() {
  ID=$(instance_id)
  echo "EC2 $ID: $(aws ec2 describe-instances --instance-ids "$ID" --query 'Reservations[0].Instances[0].State.Name' --output text)"
  echo "Endpoint: $(endpoint_status)"
  aws ssm list-commands --instance-id "$ID" --max-items 1 --query 'Commands[0].[Comment,Status]' --output text 2>/dev/null || true
  LAST=$(aws ssm list-commands --instance-id "$ID" --max-items 1 --query 'Commands[0].CommandId' --output text 2>/dev/null || true)
  [ -n "$LAST" ] && [ "$LAST" != "None" ] && aws ssm get-command-invocation --command-id "$LAST" --instance-id "$ID" \
    --query 'StandardOutputContent' --output text 2>/dev/null | tail -15 || true
}

stop() {
  RES="endpoint/$NAME/variant/main"
  aws application-autoscaling deregister-scalable-target --service-namespace sagemaker --resource-id "$RES" \
    --scalable-dimension sagemaker:variant:DesiredInstanceCount 2>/dev/null || true
  if [ "$(endpoint_status)" != "NoExiste" ]; then
    aws sagemaker delete-endpoint --endpoint-name "$NAME"
    echo "Endpoint eliminado (modelo y configuración se conservan)."
  fi
  ID=$(instance_id); aws ec2 stop-instances --instance-ids "$ID" >/dev/null
  echo "EC2 $ID deteniéndose. Recuerda End Lab."
}

case "${1:-status}" in
  start) start ;;
  stop) stop ;;
  status) status ;;
  *) echo "Uso: bash eft_window.sh start|status|stop"; exit 1 ;;
esac
