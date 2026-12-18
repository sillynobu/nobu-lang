import unittest
from contextlib import redirect_stdout
from io import StringIO
from nobu.interpreter import run_source


class NobuTests(unittest.TestCase):
    def run_nobu(self, source):
        output = StringIO()
        with redirect_stdout(output):
            run_source(source)
        return output.getvalue().strip().splitlines()

    def test_output_and_math(self):
        self.assertEqual(self.run_nobu('say(2 + 3 * 4)'), ['14'])

    def test_condition(self):
        self.assertEqual(
            self.run_nobu('when (2 < 3) { say("yes") } elsewise { say("no") }'),
            ['yes']
        )

    def test_loop(self):
        self.assertEqual(
            self.run_nobu('store n = 1\nloop (n <= 3) { say(n)\nn += 1 }'),
            ['1', '2', '3']
        )

    def test_function(self):
        self.assertEqual(
            self.run_nobu('task add(a, b) { send a + b }\nsay(add(4, 5))'),
            ['9']
        )

    def test_array_and_object(self):
        self.assertEqual(
            self.run_nobu('store a = [7, 8]\nstore p = thing { name: "Nobu" }\nsay(a[1], p.name)'),
            ['8 Nobu']
        )


if __name__ == "__main__":
    unittest.main()
