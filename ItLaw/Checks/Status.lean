import ItLaw.Basic

/-!
# Act-level references

A citation can name a whole act ("la legge 15 luglio 1994, n. 444") or an
article of an act that is no longer in force as a whole. Normattiva states
each act's status: in force, repealed, lapsed (a decree-law not converted in
time), or listed for repeal by a later act while its text is still served as
in force (a deferred repeal). The generator writes one status per cited act,
in a fixed order, and each act-level reference the index of the act it
cites; the kernel reads the status at that index.
-/
namespace ItLaw.Checks

open ItLaw

inductive ActStatus where
  | live
  | repealed
  | lapsed
  | repealListed
deriving DecidableEq, Repr

/-- The cited acts' statuses, in a fixed order. -/
abbrev Statuses := Tree ActStatus

/-- A reference to a whole act: `target` is the act's index in the status table. -/
structure ActRef where
  id : Nat
  target : Nat
deriving Repr

def statusOf (s : Statuses) (r : ActRef) : Option ActStatus := s.get r.target

/-- References whose act has status `k`. -/
def withStatus (s : Statuses) (k : ActStatus) (rs : List ActRef) : List Nat :=
  (rs.filter (fun r => statusOf s r == some k)).map ActRef.id

/-- References to an act repealed as a whole. -/
def toRepealedAct (s : Statuses) (rs : List ActRef) : List Nat := withStatus s .repealed rs

/-- References to a decree-law that lapsed. -/
def toLapsedAct (s : Statuses) (rs : List ActRef) : List Nat := withStatus s .lapsed rs

/-- References to an act listed for repeal by a later act. -/
def toRepealListedAct (s : Statuses) (rs : List ActRef) : List Nat := withStatus s .repealListed rs

/-! ## Unit checks -/

private def toyStatuses : Statuses := Tree.ofList [.live, .repealed, .lapsed, .repealListed]

private def toyActRefs : List ActRef := [⟨0, 0⟩, ⟨1, 1⟩, ⟨2, 2⟩, ⟨3, 3⟩, ⟨4, 1⟩, ⟨5, 9⟩]

example : toRepealedAct toyStatuses toyActRefs = [1, 4] := by decide +kernel
example : toLapsedAct toyStatuses toyActRefs = [2] := by decide +kernel
example : toRepealListedAct toyStatuses toyActRefs = [3] := by decide +kernel
example : withStatus toyStatuses .live toyActRefs = [0] := by decide +kernel

end ItLaw.Checks
