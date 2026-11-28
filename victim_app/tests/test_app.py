from app import app

client = app.test_client()


def test_home():
    assert client.get("/").status_code == 200


def test_divide_normal():
    assert client.get("/divide?a=10&b=2").get_json()["result"] == 5


def test_divide_by_zero_is_handled():
    # Should be a clean 400, not a 500 crash
    assert client.get("/divide?a=1&b=0").status_code == 400


def test_user_with_email():
    assert client.get("/user/1").get_json()["email"] == "asha@example.com"


def test_user_without_email():
    assert client.get("/user/2").status_code == 200


def test_health():
    assert client.get("/health").status_code == 200