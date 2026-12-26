import ItLaw.Basic

/-!
# Comma-level references

Each act gets a comma table with one row per article, in the same positions
as the act itself: the article's designation, whether its comma count is
trusted, and its commi in order (designation and repeal stub flag). A comma
reference carries the article it cites as a `Ref` does (target act, claimed
position, designation) and the comma it names.

A reference *lands* when both the act and the comma table have its article at
the claimed position, the article is in force and its comma count is trusted.
A landed reference names a **missing comma** when the article has no comma
with that designation, and a **repealed comma** when that comma is a repeal
stub. Commi reached only through a range ("commi da 1 a 8") are not reported
as repealed: a range spanning a repealed comma is ordinary drafting.
-/
namespace ItLaw.Checks

open ItLaw

/-- A comma designation: number and latin rank (2-bis is ⟨2, 2⟩). A comma 01, 02, ... that an
amendment put before comma 1 is ⟨0, 1⟩, ⟨0, 2⟩, ...: under the number 0 the second place is the
number printed after the zero, not a rank. -/
structure CommaD where
  n : Nat
  suf : Nat := 0
deriving DecidableEq, Repr

structure CommaRow where
  d : Desig
  certain : Bool
  commi : List (CommaD × Bool)
deriving Repr

abbrev CommaTable := Tree CommaRow
/-- One comma table per act, in corpus order. -/
abbrev CommaTables := Tree CommaTable

structure CommaRef where
  id : Nat
  target : Nat
  pos : Nat
  d : Desig
  c : CommaD
  ranged : Bool := false
deriving Repr

def commaRow (t : CommaTables) (r : CommaRef) : Option CommaRow :=
  (t.get r.target).bind (fun a => a.get r.pos)

def lands (c : Corpus) (t : CommaTables) (r : CommaRef) : Bool :=
  match lookup c ⟨r.id, r.target, r.d, r.pos⟩, commaRow t r with
  | some a, some w => a.d == r.d && w.d == r.d && !a.repealed && w.certain
  | _, _ => false

def hasComma (w : CommaRow) (k : CommaD) : Bool := w.commi.any (fun e => e.1 == k)

def stubComma (w : CommaRow) (k : CommaD) : Bool := w.commi.any (fun e => e.1 == k && e.2)

/-- References the comma check does not judge: the article is not where
claimed, is repealed, or its comma count is not trusted. -/
def notLanded (c : Corpus) (t : CommaTables) (rs : List CommaRef) : List Nat :=
  (rs.filter (fun r => !lands c t r)).map CommaRef.id

def missingComma (c : Corpus) (t : CommaTables) (rs : List CommaRef) : List Nat :=
  (rs.filter (fun r => lands c t r && match commaRow t r with
    | some w => !hasComma w r.c
    | none => false)).map CommaRef.id

def toRepealedComma (c : Corpus) (t : CommaTables) (rs : List CommaRef) : List Nat :=
  (rs.filter (fun r => lands c t r && !r.ranged && match commaRow t r with
    | some w => stubComma w r.c
    | none => false)).map CommaRef.id

/-! ## Unit checks on a toy corpus -/

private def toyActs : Corpus :=
  Tree.ofList [Tree.ofList [{ d := { num := 1 } }, { d := { num := 2 } }, { d := { num := 3 }, repealed := true }]]

private def toyTables : CommaTables :=
  Tree.ofList [Tree.ofList
    [⟨{ num := 1 }, true, [(⟨1, 0⟩, false), (⟨2, 0⟩, true), (⟨3, 0⟩, false)]⟩,
     ⟨{ num := 2 }, false, [(⟨1, 0⟩, false)]⟩,
     ⟨{ num := 3 }, true, [(⟨1, 0⟩, false)]⟩]]

private def toyRefs : List CommaRef :=
  [ ⟨0, 0, 0, { num := 1 }, ⟨3, 0⟩, false⟩,   -- fine
    ⟨1, 0, 0, { num := 1 }, ⟨4, 0⟩, false⟩,   -- missing
    ⟨2, 0, 0, { num := 1 }, ⟨2, 0⟩, false⟩,   -- repealed comma
    ⟨3, 0, 0, { num := 1 }, ⟨2, 0⟩, true⟩,    -- repealed, but inside a range
    ⟨4, 0, 1, { num := 2 }, ⟨5, 0⟩, false⟩,   -- comma count not trusted
    ⟨5, 0, 2, { num := 3 }, ⟨9, 0⟩, false⟩,   -- article repealed
    ⟨6, 0, 1, { num := 1 }, ⟨1, 0⟩, false⟩ ]  -- wrong position

example : missingComma toyActs toyTables toyRefs = [1] := by decide +kernel
example : toRepealedComma toyActs toyTables toyRefs = [2] := by decide +kernel
example : notLanded toyActs toyTables toyRefs = [4, 5, 6] := by decide +kernel

/-- Article 1 has a repealed comma 01 before its comma 1; article 2 a comma 01 before a repealed comma 1. -/
private def zeroTables : CommaTables :=
  Tree.ofList [Tree.ofList
    [⟨{ num := 1 }, true, [(⟨0, 1⟩, true), (⟨1, 0⟩, false)]⟩,
     ⟨{ num := 2 }, true, [(⟨0, 1⟩, false), (⟨1, 0⟩, true)]⟩,
     ⟨{ num := 3 }, true, []⟩]]

private def zeroRefs : List CommaRef :=
  [ ⟨0, 0, 0, { num := 1 }, ⟨0, 1⟩, false⟩,   -- art. 1, comma 01: repealed
    ⟨1, 0, 0, { num := 1 }, ⟨1, 0⟩, false⟩,   -- art. 1, comma 1: fine
    ⟨2, 0, 1, { num := 2 }, ⟨0, 1⟩, false⟩,   -- art. 2, comma 01: fine
    ⟨3, 0, 1, { num := 2 }, ⟨1, 0⟩, false⟩,   -- art. 2, comma 1: repealed
    ⟨4, 0, 0, { num := 1 }, ⟨0, 2⟩, false⟩ ]  -- art. 1, comma 02: missing

example : toRepealedComma toyActs zeroTables zeroRefs = [0, 3] := by decide +kernel
example : missingComma toyActs zeroTables zeroRefs = [4] := by decide +kernel

end ItLaw.Checks
