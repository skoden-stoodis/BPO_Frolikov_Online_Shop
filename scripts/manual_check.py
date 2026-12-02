import json
import sys
import time
import urllib.error
import urllib.request

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"


def call(method: str, path: str, body: dict | None = None, token: str | None = None):
    url = f"{BASE_URL}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        return exc.code, (json.loads(raw) if raw else None)


def check(label: str, status: int, expected: int, payload):
    ok = status == expected
    mark = "OK " if ok else "FAIL"
    print(f"[{mark}] {label}: expected {expected}, got {status}")
    if not ok:
        print("      ->", payload)
    return ok


def main() -> int:
    print(f"Checking {BASE_URL} ...")
    all_ok = True

    status, payload = call("GET", "/api/health")
    all_ok &= check("health check", status, 200, payload)

    email = f"manual-check-{int(time.time())}@example.com"
    status, payload = call("POST", "/api/auth/register", {
        "email": email, "password": "password123", "full_name": "Manual Check",
    })
    all_ok &= check("register", status, 201, payload)

    status, payload = call("POST", "/api/auth/login", {"email": email, "password": "password123"})
    all_ok &= check("login", status, 200, payload)
    token = payload["access_token"] if payload else None

    status, payload = call("GET", "/api/users/me", token=token)
    all_ok &= check("get my profile (authenticated)", status, 200, payload)

    status, payload = call("GET", "/api/users/me")
    all_ok &= check("get my profile WITHOUT token (should be rejected)", status, 401, payload)

    status, payload = call("GET", "/api/categories")
    all_ok &= check("list categories (public)", status, 200, payload)

    status, payload = call("GET", "/api/products")
    all_ok &= check("list products (public)", status, 200, payload)

    status, payload = call("POST", "/api/products", {"name": "x", "price": "1.0"}, token=token)
    all_ok &= check("create product as plain customer (should be forbidden)", status, 403, payload)

    status, payload = call("POST", "/api/addresses", {
        "city": "Warsaw", "street": "Test st 1", "zip_code": "00-001",
    }, token=token)
    all_ok &= check("add address", status, 201, payload)

    status, payload = call("GET", "/api/cart", token=token)
    all_ok &= check("view (empty) cart", status, 200, payload)

    print()
    print("ALL CHECKS PASSED" if all_ok else "SOME CHECKS FAILED — see FAIL lines above")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
