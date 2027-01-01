import unittest

from mirza.speech.segments import Segments


class SegmentTests(unittest.TestCase):
    def test_fragmented_input_across_switch(self):
        segments = Segments('fa')
        segments.feed(b'abcdefghij')
        del segments.current.pending[:4]  # already sent to the first recognizer
        segments.switch('en')
        segments.feed(b'kl')
        self.assertEqual(segments.current.pending, b'efgh')
        segments.finish()
        self.assertEqual(segments.current.pending, b'ijkl')
        self.assertEqual(segments.current.offset, 2)
        self.assertEqual(segments.captured, 12)

    def test_rapid_switches_do_not_queue_empty_models(self):
        segments = Segments('fa')
        segments.feed(b'abcde')
        segments.switch('auto')
        segments.feed(b'f')
        segments.switch('en')
        segments.switch('en')
        self.assertEqual(len(segments), 2)
        self.assertEqual(segments.current.pending, b'abcd')
        segments.finish()
        self.assertEqual(segments.current.pending, b'ef')
        self.assertEqual(segments.current.language, 'en')

    def test_new_auto_segment_ignores_previous_detection(self):
        segments = Segments('auto')
        self.assertEqual(segments.next_language('fa'), 'en')
        segments.feed(bytes(4))
        segments.switch('en')
        segments.feed(bytes(4))
        segments.switch('auto')
        self.assertEqual(segments.next_language('fa'), 'fa')
