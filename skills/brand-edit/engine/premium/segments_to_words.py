"""Turn translated segments into timed caption words.

Usage: python segments_to_words.py <segments_en.json> <words.json>
Input: [{"start": 1.2, "end": 4.8, "text": "English translation of this segment"}, ...]
Each segment's duration is split across its English words in proportion to word length
(+ a small constant so short words still get screen time). Use with transcribe.py
--language ta for Tamil speech with English captions.
"""
import json
import sys


def main():
    segs = json.load(open(sys.argv[1], encoding="utf-8"))
    out = []
    for s in segs:
        ws = s["text"].split()
        if not ws:
            continue
        weights = [len(w) + 2 for w in ws]
        total = sum(weights)
        t = s["start"]
        span = s["end"] - s["start"]
        for w, k in zip(ws, weights):
            d = span * k / total
            out.append({"text": w, "start": round(t, 3), "end": round(t + d, 3)})
            t += d
    json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(out)} words -> {sys.argv[2]}")


if __name__ == "__main__":
    main()
