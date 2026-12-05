"""RAG step 2: split the policy into clauses and rank them with BM25 keyword search."""
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = ROOT / "data" / "policy" / "doa_policy.md"

# Common words carry no signal. "policy" is here because every clause is about the policy.
STOPWORDS = {
    "a", "an", "the", "of", "to", "for", "on", "in", "and", "or", "who", "what", "when",
    "where", "which", "how", "why", "is", "are", "was", "be", "by", "it", "as", "at", "if",
    "that", "this", "with", "from", "than", "any", "does", "do", "can", "may", "must",
    "should", "not", "no", "there", "their", "they", "i", "we", "you", "my", "our",
    "policy", "document", "about", "per", "into", "has", "have", "then", "so",
}

SECTION = re.compile(r"^##\s+(\d+\.\s+.*)")
CLAUSE = re.compile(r"^(\d+\.\d+)\s+(.*)")


def tokenize(text):
    text = re.sub(r"(?<=\d),(?=\d)", "", text.lower())   # 60,000 -> 60000
    tokens = []
    for t in re.findall(r"[a-z0-9]+", text):
        if t in STOPWORDS:
            continue
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]                                    # crude stemming: limits -> limit
        tokens.append(t)
    return tokens


def load_chunks(path=POLICY_PATH):
    """One chunk per numbered clause, remembering which section it belongs to."""
    chunks, section, current = [], "", None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = SECTION.match(line)
        if m:
            section, current = m.group(1).strip(), None
            continue
        m = CLAUSE.match(line)
        if m:
            current = {"id": m.group(1), "section": section, "text": m.group(2).strip()}
            chunks.append(current)
        elif current is not None and line.strip():
            current["text"] += "\n" + line.strip()        # table rows, continuation lines
    return chunks


class PolicyIndex:
    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        # The section title is indexed too, so "split purchases" finds clauses in section 5
        self.docs = [tokenize(c["section"] + " " + c["text"]) for c in chunks]
        self.tf = [Counter(d) for d in self.docs]
        self.avgdl = sum(len(d) for d in self.docs) / len(self.docs)
        df = Counter()
        for d in self.docs:
            df.update(set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def _score(self, query_tokens, i):
        score, length = 0.0, len(self.docs[i])
        for t in query_tokens:
            f = self.tf[i].get(t, 0)
            if f:
                norm = f + self.k1 * (1 - self.b + self.b * length / self.avgdl)
                score += self.idf[t] * f * (self.k1 + 1) / norm
        return score

    def search(self, query, k=3):
        q = set(tokenize(query))
        scored = [(self._score(q, i), i) for i in range(len(self.chunks))]
        scored = sorted((s for s in scored if s[0] > 0), key=lambda s: -s[0])
        return [{**self.chunks[i], "score": round(s, 3)} for s, i in scored[:k]]


QUESTIONS = [
    "What is the limit for a Level 2 approver?",
    "Who must approve a 60,000 purchase?",
    "Can a Level 3 approver approve a 20,000 purchase directly?",
    "What happens if someone splits a purchase to avoid a limit?",
    "How fast must a Level 4 approver decide?",
    "What is the policy on lunch reimbursements?",
]

if __name__ == "__main__":
    index = PolicyIndex(load_chunks())
    print(f"{len(index.chunks)} chunks loaded\n")
    for q in QUESTIONS:
        print("Q:", q)
        hits = index.search(q)
        if not hits:
            print("   (no match)")
        for h in hits:
            print(f"   {h['id']:<4} score {h['score']:<6} {h['text'].splitlines()[0][:70]}")
        print()