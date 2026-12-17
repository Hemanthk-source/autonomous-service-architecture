"""Autonomous Service Architecture - simple base project.

Control loop: Monitor -> Analyze -> Plan -> Execute
Run: python autonomous_service.py   (Python 3.8+, no extra packages)
"""
import random
from dataclasses import dataclass, field
import time


def log(source, message):
    print(f"[{time.strftime('%H:%M:%S')}] {source:<12} {message}")


@dataclass
class Instance:
    """One running copy of a service (simulated)."""
    name: str
    healthy: bool = True

    def handle(self, requests):
        # A small random chance of crashing while working
        if random.random() < 0.08:
            self.healthy = False


@dataclass
class Service:
    name: str
    capacity: int              # requests one instance can handle per cycle
    min_instances: int = 1
    max_instances: int = 5
    instances: list = field(default_factory=list)
    next_id: int = 1

    def __post_init__(self):
        for _ in range(self.min_instances):
            self.add_instance()

    def add_instance(self):
        instance = Instance(f"{self.name}-{self.next_id}")
        self.next_id += 1
        self.instances.append(instance)
        return instance

    def healthy_instances(self):
        return [i for i in self.instances if i.healthy]

    def process(self, requests):
        """Share requests among healthy instances."""
        alive = self.healthy_instances()
        for instance in alive:
            instance.handle(requests // len(alive))


class Monitor:
    """Collects the current state of a service."""
    def collect(self, service, requests):
        alive = len(service.healthy_instances())
        load = requests / (alive * service.capacity) if alive else float("inf")
        return {
            "requests": requests,
            "total": len(service.instances),
            "healthy": alive,
            "load": load,
        }


class Analyzer:
    """Finds problems in the collected metrics."""
    def analyze(self, service, m):
        problems = []
        if m["healthy"] < m["total"]:
            problems.append("failed_instance")
        if m["load"] > 0.8:
            problems.append("overloaded")
        elif m["load"] < 0.3 and m["total"] > service.min_instances:
            problems.append("underused")
        return problems


class Planner:
    """Decides which actions fix the problems."""
    RULES = {
        "failed_instance": "heal",
        "overloaded": "scale_up",
        "underused": "scale_down",
    }

    def plan(self, problems):
        return [self.RULES[p] for p in problems]


class Executor:
    """Carries out the actions without human help."""
    def execute(self, service, action):
        if action == "heal":
            for bad in [i for i in service.instances if not i.healthy]:
                service.instances.remove(bad)
                new = service.add_instance()
                log(service.name, f"HEAL: replaced {bad.name} with {new.name}")
        elif action == "scale_up" and len(service.instances) < service.max_instances:
            new = service.add_instance()
            log(service.name, f"SCALE UP: added {new.name}")
        elif action == "scale_down" and len(service.instances) > service.min_instances:
            old = service.instances.pop()
            log(service.name, f"SCALE DOWN: removed {old.name}")


class Orchestrator:
    """Runs the autonomous control loop for all services."""
    def __init__(self, services):
        self.services = services
        self.monitor = Monitor()
        self.analyzer = Analyzer()
        self.planner = Planner()
        self.executor = Executor()

    def tick(self, service, requests):
        service.process(requests)
        metrics = self.monitor.collect(service, requests)
        log(service.name, f"requests={requests} healthy="
            f"{metrics['healthy']}/{metrics['total']} load={metrics['load']:.0%}")
        for action in self.planner.plan(self.analyzer.analyze(service, metrics)):
            self.executor.execute(service, action)

    def run(self, cycles=10, delay=1.0):
        for cycle in range(1, cycles + 1):
            print(f"\n--- Cycle {cycle} ---")
            for service in self.services:
                self.tick(service, random.randint(20, 400))
            time.sleep(delay)


if __name__ == "__main__":
    services = [
        Service("auth", capacity=100),
        Service("orders", capacity=80, min_instances=2),
        Service("payments", capacity=60, min_instances=2, max_instances=8),
    ]
    Orchestrator(services).run()
