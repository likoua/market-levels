import unittest
from levels import demo, m


class TestLevels(unittest.TestCase):
    def test_snapshot(self):
        a = demo()
        self.assertEqual((a['support'], a['resistance'], a['volumeRatio']), (98,102,2))

    def test_breakout(self):
        self.assertEqual(m.levels(demo()['candles'][:-1], 103)[1], (None,None))

    def test_short_history(self):
        with self.assertRaises(ValueError):
            m.bars('[]', 'Binance', 0)
