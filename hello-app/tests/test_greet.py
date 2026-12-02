import unittest

from hello_app import greet


class GreetTests(unittest.TestCase):
    def test_default(self):
        self.assertEqual(greet(), "Hello, world!")

    def test_name(self):
        self.assertEqual(greet("Tony"), "Hello, Tony!")

    def test_blank_name_falls_back(self):
        self.assertEqual(greet("   "), "Hello, world!")


if __name__ == "__main__":
    unittest.main()
