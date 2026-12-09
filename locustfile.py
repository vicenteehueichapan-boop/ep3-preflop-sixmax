"""Carga realista: cada usuario es un alumno con su sesión invitada.

Cada sesión respeta el límite de 120 solicitudes/minuto (espera de 0,8-1,2 s entre tareas).
Las manos y situaciones son aleatorias para ejercitar todo el catálogo y los paneles de negocio.
"""
import random

from locust import HttpUser, between, task

from app.policy import expected_actions, policy

RANKS = "23456789TJQKA"
SUITS = "shdc"
DECK = [r + s for r in RANKS for s in SUITS]
SCENARIOS = list(policy()["scenarios"])


def random_analysis():
    scenario = random.choice(SCENARIOS)
    cards = random.sample(DECK, 2)
    return {"scenario": scenario, "cards": cards, "actions": expected_actions(scenario)}


class Student(HttpUser):
    wait_time = between(.8, 1.2)

    def on_start(self):
        response = self.client.post('/v1/demo/session')
        response.raise_for_status()

    @task(5)
    def analyze(self):
        self.client.post('/v1/analyses', json=random_analysis(), name='/v1/analyses')

    @task
    def dashboard(self):
        self.client.get('/v1/dashboard')

    @task
    def catalog(self):
        self.client.get('/v1/catalog')
