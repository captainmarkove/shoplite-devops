"""Step load shape: the number of users is increased gradually to trigger autoscaling."""
from locust import LoadTestShape

from locustfile import Shopper  # noqa: F401  (user class used by Locust)

# (end time in seconds, users, spawn rate)
STEPS = [
    (60, 10, 5),
    (120, 30, 5),
    (180, 60, 10),
    (300, 90, 10),
]


class StepLoad(LoadTestShape):
    def tick(self):
        run_time = self.get_run_time()
        for end, users, rate in STEPS:
            if run_time < end:
                return users, rate
        return None
