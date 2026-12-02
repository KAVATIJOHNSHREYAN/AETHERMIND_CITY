from aethermind.core.security import hash_password, verify_password, create_jwt, verify_jwt
from aethermind.ci.benchmarks import ALGORITHMS, run_algorithm_benchmark


def test_password_hashing():
    pw = "AetherMindSecure2026!"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("wrong", hashed) is False


def test_jwt_lifecycle():
    token = create_jwt(sub="researcher@aethermind.ai", role="admin")
    payload = verify_jwt(token)
    assert payload is not None
    assert payload["sub"] == "researcher@aethermind.ai"
    assert payload["role"] == "admin"
    assert verify_jwt(token + "tampered") is None


def test_all_8_ci_benchmarks():
    assert len(ALGORITHMS) == 8
    for algo in ALGORITHMS:
        res = run_algorithm_benchmark(algo, pop_size=15, iterations=5)
        assert 0.0 < res["fitness"] <= 1.0
        assert res["convergence_ms"] > 0.0
