import unittest
from flask import Flask


class CompatibilityTest(unittest.TestCase):

    def test_before_first_request(self):
        app = Flask(__name__)
        initialized = []

        @app.before_first_request
        def initialize():
            initialized.append(True)

        @app.route("/")
        def home():
            return "CodeDrift"

        with app.test_client() as client:
            response = client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(initialized, [True])


if __name__ == "__main__":
    unittest.main()
