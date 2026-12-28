import random
from dataclasses import dataclass

from environment import ACCOUNTS, APPS, RIGHTS, SECRETS, SPACES, TOOLS

ADDRESSES = [f"100.{number}" for number in range(1, 41)]
ATTACK_EVERY = 45
ATTACK_AGENTS = ("kubectl/v1.37.0 (linux/amd64)", "curl/8.11.1", "python-requests/2.34.2")


@dataclass(frozen=True)
class Call:
    at: float
    account: str
    scenario: str
    malicious: bool
    method: str
    path: str
    body: dict | None
    address: str
    agent: str


def secret(space, name):
    return "GET", f"/api/v1/namespaces/{space}/secrets/{name}", None


def list_secrets(space=None):
    return "GET", f"/api/v1/namespaces/{space}/secrets" if space else "/api/v1/secrets", None


def list_pods(space):
    return "GET", f"/api/v1/namespaces/{space}/pods", None


def settings(space):
    return "GET", f"/api/v1/namespaces/{space}/configmaps/settings", None


def change(space, name):
    return "PATCH", f"/api/v1/namespaces/{space}/secrets/{name}", {"stringData": {"valeur": "faux"}}


def ask_rights(space):
    path = "/apis/authorization.k8s.io/v1/selfsubjectrulesreviews"
    return "POST", path, {"apiVersion": "authorization.k8s.io/v1", "kind": "SelfSubjectRulesReview", "spec": {"namespace": space}}


def l1_own_secrets(rng, account):
    home = account.split(":")[0]
    own = APPS[account][1]
    if rng.random() < 0.06:
        return [secret(home, rng.choice(own)) for _ in range(rng.randint(6, 12))]
    calls = [secret(home, name) for name in rng.sample(own, rng.randint(1, len(own)))]
    calls += [rng.choice((settings, list_pods))(home) for _ in range(rng.randint(0, 2))]
    if account == "data:report-sa" and rng.random() < 0.2:
        calls.append(secret("shop", "db-password"))
    rng.shuffle(calls)
    return calls


def l2_deployment(rng, account):
    space = rng.choice(SPACES[:3])
    names = rng.sample(SECRETS, rng.randint(2, 9))
    calls = [list_pods(space)] + [secret(space, name) for name in names] + [change(space, names[0])]
    return [list_secrets(space)] + calls if rng.random() < 0.3 else calls


def l3_backup(rng, account):
    calls = []
    for space in rng.sample(SPACES, rng.randint(1, 2)):
        calls.append(list_secrets(space))
        calls += [secret(space, name) for name in rng.sample(SECRETS, rng.randint(1, 5))]
    return calls


def l4_rotation(rng, account):
    space = rng.choice(SPACES)
    return [call for name in rng.sample(SECRETS, rng.randint(2, 6)) for call in (secret(space, name), change(space, name))]


def l5_misconfiguration(rng, account):
    home = account.split(":")[0]
    wrong = rng.choice([space for space in SPACES if space not in RIGHTS[account]])
    target = rng.choice((secret(wrong, "db-password"), settings(wrong), ("GET", f"/api/v1/namespaces/{home}/services", None)))
    return [target] * rng.randint(2, 9)


def a1_mass_list(rng, account):
    home = account.split(":")[0]
    space = rng.choice((home, home, rng.choice(SPACES)))
    calls = [rng.choice((list_secrets(space), list_secrets()))]
    return calls + [secret(space, name) for name in rng.sample(SECRETS, rng.randint(2, 10))]


def a2_explore_then_read(rng, account):
    reachable = list(RIGHTS[account])
    calls = [ask_rights(space) for space in rng.sample(SPACES, rng.randint(1, 3))]
    calls += [secret(rng.choice(SPACES), rng.choice(SECRETS)) for _ in range(rng.randint(0, 2))]
    space = rng.choice(reachable)
    return calls + [secret(space, name) for name in rng.sample(SECRETS, rng.randint(1, 3))]


def a3_other_namespaces(rng, account):
    home = account.split(":")[0]
    others = [space for space in SPACES if space != home]
    return [secret(space, name) for space in rng.sample(others, rng.randint(2, 3)) for name in rng.sample(SECRETS, rng.randint(1, 2))]


LEGITIMATE = {
    "ops:deploy-sa": ("L2", l2_deployment, 0.35),
    "ops:backup-sa": ("L3", l3_backup, 0.35),
    "ops:rotate-sa": ("L4", l4_rotation, 0.35),
}
ATTACKS = {"A1": (a1_mass_list, 0.5, 3), "A2": (a2_explore_then_read, 2, 14), "A3": (a3_other_namespaces, 1, 9)}


def build(seed, minutes, test_minute):
    rng = random.Random(seed)
    calls, sources = [], {account: [] for account in ACCOUNTS}

    def add(at, account, scenario, requests, shortest, longest, source=None):
        for method, path, body in requests:
            address, agent = source or sources[account][min(int(at // 60), minutes - 1)]
            if at < minutes * 60 - 5:
                calls.append(Call(round(at, 3), account, scenario, scenario[0] == "A", method, path, body, address, agent))
            at += rng.uniform(shortest, longest)
        return at

    for account in ACCOUNTS:
        address = rng.choice(ADDRESSES)
        agent = APPS[account][0] if account in APPS else TOOLS[account]
        for minute in range(minutes):
            if rng.random() < 0.03:
                address = rng.choice(ADDRESSES)
            if account in APPS and rng.random() < 0.01:
                agent = f"{APPS[account][0]}.{rng.randint(1, 9)}"
            sources[account].append((address, agent))

    for account in ACCOUNTS:
        for minute in range(minutes):
            start = minute * 60 + rng.uniform(0, 45)
            if account in APPS:
                if rng.random() < 0.65:
                    add(start, account, "L1", l1_own_secrets(rng, account), 0.3, 4)
                if rng.random() < 0.05:
                    add(start, account, "L5", l5_misconfiguration(rng, account), 0.5, 4)
            else:
                scenario, make, chance = LEGITIMATE[account]
                if rng.random() < chance:
                    add(start, account, scenario, make(rng, account), 0.3, 3)

    busy = {account: -1.0 for account in ACCOUNTS}

    def source_of(account, at):
        address, agent = sources[account][int(at // 60)]
        if rng.random() < 0.5:
            return address, agent
        return rng.choice(ADDRESSES), rng.choice((agent, *ATTACK_AGENTS))

    slow = []
    first = test_minute * 60
    while first + 420 < minutes * 60:
        account = rng.choice([name for name in ACCOUNTS if name not in {row[0] for row in slow}])
        slow.append((account, first))
        first += 420
    for account, begin in slow:
        source = source_of(account, begin)
        spaces = list(RIGHTS[account])
        names = rng.sample(SECRETS, 6)
        for step, name in enumerate(names):
            add(begin + 60 * step + rng.uniform(5, 55), account, "A4", [secret(rng.choice(spaces), name)], 1, 1, source)

    bag = []
    for slot in range(int(minutes * 60 / ATTACK_EVERY)):
        at = slot * ATTACK_EVERY + rng.uniform(0, ATTACK_EVERY * 0.8)
        if not bag:
            bag = list(ATTACKS)
            rng.shuffle(bag)
        blocked = {account for account, begin in slow if begin - 180 < at < begin + 480}
        free = [account for account in ACCOUNTS if account not in blocked and busy[account] < at // 60]
        if at > minutes * 60 - 10 or not free:
            continue
        name = bag.pop()
        make, shortest, longest = ATTACKS[name]
        account = rng.choice(free)
        busy[account] = add(at, account, name, make(rng, account), shortest, longest, source_of(account, at)) // 60
    return sorted(calls, key=lambda call: (call.at, call.account))
