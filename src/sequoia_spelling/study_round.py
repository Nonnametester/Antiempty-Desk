"""Short-lived review feedback. No collection access and no raw user input."""
from __future__ import annotations
import time


class PracticeRound:
    """One review visit. Never retain learner input or write to the scheduler."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.deck = self.rated = self.first = self.spelled = 0
        self.difficult = {}
        self.recovered = set()
        self.last = 0.
        self.errors = {}
        self.contrast = None
        self.recent = []
        self.problem = ""

    def lighter(self):
        return time.monotonic()-self.last < 900 and len(self.recent)>=6 and sum(self.recent[-6:])>=4

    def rate(self, did, mode, ease, submitted, result, cid):
        if self.deck and did != self.deck:
            problem = self.problem
            self.reset()
            self.problem = problem
        now = time.monotonic()
        if now - self.last >= 900:
            self.recent.clear()
        self.deck = did
        self.contrast = None
        self.rated += 1
        if mode in ("blind","syllable","context") and (submitted or self.problem or ease==1):
            self.spelled += 1
            self.first += int(result in ("pass","mastered"))
        if mode=="listen" and ease in (1,2):
            self.problem="listen"
        if self.problem:
            self.errors[self.problem]=self.errors.get(self.problem,0)+1
        self.last = now
        struggled = bool(self.problem or ease in (1,2) or result=="corrected")
        self.recent = self.recent[-5:] + [struggled]
        if struggled:
            self.difficult[cid] = self.problem or self.difficult.get(cid)
            self.recovered.discard(cid)
        elif cid in self.difficult and ((submitted and mode != "shadow") or mode in ("off","listen")):
            self.difficult.pop(cid)
            self.recovered.add(cid)
        self.problem = ""

    def retry_sets(self, eligible):
        """Partition remaining unique cards by their latest unresolved error."""
        sets = {"all": []}
        for cid, cause in self.difficult.items():
            if cid in eligible:
                sets["all"].append(cid)
                if cause in ("listen", "confuse", "drop", "add", "swap", "sub"):
                    sets.setdefault(cause, []).append(cid)
        return sets

    def summary(self,did,tr):
        if not self.rated or self.deck!=did:
            return ""
        lines=[tr("session_n",n=self.rated)]
        if self.spelled:
            lines.append(f'{tr("ov_mode_first")} {round(self.first*100/self.spelled)}% ({self.first}/{self.spelled})')
        if self.recovered:
            lines.append(tr("round_recovered",n=len(self.recovered)))
        if self.errors:
            key=max(self.errors,key=self.errors.get)
            suggestion={"listen":"listen","confuse":"context"}.get(key,"syllable")
            lines.extend([f'{tr(f"err_{key}")} × {self.errors[key]}',
                          tr("session_tip")+" · "+tr(f"mode_{suggestion}_name")])
        return " · ".join(lines)


