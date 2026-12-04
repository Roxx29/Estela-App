import unittest

from brillomusical import ytsearch


def item(vid, title, sub, thumbs):
    col = lambda runs: {"musicResponsiveListItemFlexColumnRenderer": {"text": {"runs": [{"text": t} for t in runs]}}}
    return {"musicResponsiveListItemRenderer": {
        "thumbnail": {"musicThumbnailRenderer": {"thumbnail": {"thumbnails": [{"url": u} for u in thumbs]}}},
        "playlistItemData": {"videoId": vid},
        "flexColumns": [col([title]), col(sub)]}}


DATA = {"contents": {"list": [
    item("abcdefghijk", "Feather", ["Canción", " • ", "Nujabes", " • ", "Modal Soul", " • ", "3:41"],
         ["https://x/60.jpg", "https://x/120.jpg"]),
    item("bad", "Sin id válido", ["Nujabes"], []),
    item("lmnopqrstuv", "Largo", ["Vídeo", " • ", "Otro", " • ", "1:02:03"], ["http://x/insegura.jpg"]),
]}}


class TestYtsearch(unittest.TestCase):
    def test_cards(self):
        c = ytsearch.cards(DATA)
        self.assertEqual(c[0], {"id": "abcdefghijk", "title": "Feather", "artist": "Nujabes", "dur": 221.0,
                                "thumb": "https://x/120.jpg"})
        self.assertEqual(len(c), 2)  # el de id inválido no cuenta
        self.assertEqual((c[1]["dur"], c[1]["thumb"]), (3723.0, ""))  # http no se acepta

    def test_parse_pick_igual(self):
        r = ytsearch.parse(DATA)
        self.assertEqual(r[0], ("abcdefghijk", "Feather", "Nujabes", 221.0))
        self.assertEqual(ytsearch.pick(r, 223)[0], "abcdefghijk")
        self.assertIsNone(ytsearch.pick(r, 500))
        self.assertEqual(ytsearch.cards({}), [])


if __name__ == "__main__":
    unittest.main()
