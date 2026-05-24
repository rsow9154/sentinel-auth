import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from datetime import datetime
from collections import defaultdict, deque
from models import LoginAttempt, AnomalyReport, AnomalyDetail
import threading


class AnomalyDetector:
    def __init__(self):
        self.is_trained = False
        self.models: dict[str, IsolationForest] = {}
        self.scalers: dict[str, StandardScaler] = {}
        self.request_history: dict[str, deque] = defaultdict(lambda: deque(maxlen=100))
        self.stats = {
            "total_requests": 0,
            "blocked": 0,
            "alerts": 0,
            "ok": 0,
        }
        self._lock = threading.Lock()

    def _generate_training_data(self, n=500):
        """Génère des données normales d'entraînement."""
        np.random.seed(42)

        # Features : [heure (0-23), minute, jour_semaine, nb_requetes_1min, score_geo]
        hours = np.random.normal(loc=12, scale=3, size=n).clip(8, 18)
        minutes = np.random.uniform(0, 59, n)
        days = np.random.randint(0, 5, n)           # Lundi–Vendredi
        req_rate = np.random.normal(loc=5, scale=2, size=n).clip(0, 20)
        geo_score = np.random.normal(loc=0.1, scale=0.05, size=n).clip(0, 1)

        return np.column_stack([hours, minutes, days, req_rate, geo_score])

    def train(self):
        """Entraîne les modèles IsolationForest sur des données normales."""
        X = self._generate_training_data()

        for name, indices in {
            "comportement": [0, 1, 2],
            "frequence": [3],
            "geoloc": [4],
            "global": [0, 1, 2, 3, 4],
        }.items():
            X_sub = X[:, indices]
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X_sub)

            model = IsolationForest(
                n_estimators=100,
                contamination=0.05,
                random_state=42,
            )
            model.fit(X_scaled)

            self.models[name] = model
            self.scalers[name] = scaler

        self.is_trained = True

    def _extract_features(self, attempt: LoginAttempt) -> dict[str, np.ndarray]:
        now = datetime.utcnow()
        hour = attempt.hour if attempt.hour is not None else now.hour
        minute = attempt.minute if attempt.minute is not None else now.minute
        day = attempt.day_of_week if attempt.day_of_week is not None else now.weekday()

        with self._lock:
            history = self.request_history[attempt.ip or "unknown"]
            history.append(now.timestamp())
            recent = [t for t in history if now.timestamp() - t < 60]
            req_rate = len(recent)

        geo_score = attempt.geo_anomaly_score if attempt.geo_anomaly_score is not None else 0.1

        return {
            "comportement": np.array([[hour, minute, day]]),
            "frequence": np.array([[req_rate]]),
            "geoloc": np.array([[geo_score]]),
            "global": np.array([[hour, minute, day, req_rate, geo_score]]),
        }

    def _score_to_risk(self, raw_score: float) -> float:
        """Convertit le score IsolationForest [-1, 1] en risque [0, 1]."""
        return float(np.clip((0.5 - raw_score) / 0.5, 0, 1))

    def analyze(self, attempt: LoginAttempt) -> AnomalyReport:
        if not self.is_trained:
            raise RuntimeError("Modèles non entraînés")

        features = self._extract_features(attempt)
        details: list[AnomalyDetail] = []
        scores = []

        labels = {
            "comportement": "Comportement temporel",
            "frequence": "Fréquence de requêtes",
            "geoloc": "Géolocalisation",
            "global": "Score global",
        }

        for name, X in features.items():
            X_scaled = self.scalers[name].transform(X)
            raw = self.models[name].score_samples(X_scaled)[0]
            risk = self._score_to_risk(raw)
            scores.append(risk)
            details.append(AnomalyDetail(
                model=labels[name],
                risk_score=round(risk, 3),
                is_anomaly=risk > 0.6,
            ))

        global_risk = round(float(np.mean(scores)), 3)

        if global_risk > 0.7:
            decision = "BLOCKED"
            reason = "Risque élevé détecté par les modèles IA"
        elif global_risk > 0.45:
            decision = "ALERT"
            reason = "Activité suspecte — vérification recommandée"
        else:
            decision = "OK"
            reason = "Authentification normale"

        with self._lock:
            self.stats["total_requests"] += 1
            if decision == "BLOCKED":
                self.stats["blocked"] += 1
            elif decision == "ALERT":
                self.stats["alerts"] += 1
            else:
                self.stats["ok"] += 1

        return AnomalyReport(
            ip=attempt.ip or "unknown",
            username=attempt.username or "anonymous",
            decision=decision,
            reason=reason,
            global_risk=global_risk,
            details=details,
            timestamp=datetime.utcnow().isoformat(),
        )

    def get_stats(self) -> dict:
        with self._lock:
            return {**self.stats, "models": list(self.models.keys())}
