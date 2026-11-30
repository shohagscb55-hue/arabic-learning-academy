"""Load test: public visitors on the website and signed-in learners on the API.

    python scripts/make_load_tokens.py 20            # learner accounts + tokens (development data only)
    python -m locust -f scripts/locustfile.py --headless -u 30 -r 5 -t 60s --csv load

WEB_URL (default http://127.0.0.1:3100) and API_URL (default http://127.0.0.1:8100) select the targets.
"""
import json
import os
import random
from pathlib import Path

from locust import HttpUser, between, task

WEB = os.getenv("WEB_URL", "http://127.0.0.1:3100")
API = os.getenv("API_URL", "http://127.0.0.1:8100")
TOKENS = json.loads((Path(__file__).parent / "load_tokens.json").read_text()) if (Path(__file__).parent / "load_tokens.json").exists() else []
LESSONS = [1, 5, 14, 20, 28, 34, 41]


class Visitor(HttpUser):
    """Someone arriving from a search engine: cached public pages."""

    host = WEB
    weight = 3
    wait_time = between(1, 3)

    @task(3)
    def home(self):
        self.client.get(random.choice(["/bn", "/en", "/ar"]), name="/[locale]")

    @task(4)
    def lesson(self):
        self.client.get(f"/bn/lessons/{random.choice(LESSONS)}", name="/bn/lessons/[id]")

    @task(2)
    def saudi(self):
        self.client.get("/bn/saudi")

    @task(1)
    def course(self):
        self.client.get("/bn/courses/madinah-companion", name="/bn/courses/[slug]")


class Learner(HttpUser):
    """A signed-in learner using the app / website API."""

    host = API
    weight = 2
    wait_time = between(1, 4)

    def on_start(self):
        token = random.choice(TOKENS) if TOKENS else ""
        self.client.headers["Authorization"] = f"Bearer {token}"

    @task(2)
    def dashboard(self):
        self.client.get("/api/v1/progress/dashboard/", name="dashboard")

    @task(4)
    def lesson(self):
        self.client.get(f"/api/v1/lessons/{random.choice(LESSONS)}/", name="lesson detail")

    @task(3)
    def answer(self):
        self.client.post("/api/v1/exercises/questions/260/check/", json={"response_text": "كتاب"}, name="check answer")

    @task(1)
    def revision(self):
        self.client.get("/api/v1/revision/", name="revision")

    @task(1)
    def phrases(self):
        self.client.get("/api/v1/saudi/expressions/?situation=shopping", name="saudi phrases")
