/-!
# The checking kernel

Everything the generated files prove goes through the definitions here.
An act is a balanced tree of articles whose in-order traversal is the
source order, so the kernel finds the article at a position in O(log n)
steps. A reference carries the designation it cites and the position where
the generator claims that designation sits; the kernel checks the claim with
one lookup.
A reference that fails the lookup is reported as dangling only if the kernel
also finds that the designation appears nowhere in the target act.
-/
namespace ItLaw

/-- An article designation: number, latin rank (bis = 2, ter = 3, ...),
dot sub-number (648-ter.1), slash index (314/2). -/
structure Desig where
  num : Nat
  suf : Nat := 0
  dot : Nat := 0
  slash : Nat := 0
deriving DecidableEq, Repr

/-- Strict lexicographic order on designations: the order of a code. -/
def Desig.lt (a b : Desig) : Bool :=
  a.num < b.num || (a.num == b.num &&
  (a.suf < b.suf || (a.suf == b.suf &&
  (a.dot < b.dot || (a.dot == b.dot && a.slash < b.slash)))))

structure Article where
  d : Desig
  repealed : Bool := false
deriving DecidableEq, Repr

/-- A tree whose nodes store the number of leaves on their left, so `get`
walks one path from the root, and `toList` (in-order) is the source order. -/
inductive Tree (α : Type) where
  | nil : Tree α
  | leaf (x : α) : Tree α
  | node (n : Nat) (l r : Tree α) : Tree α
deriving Repr

namespace Tree

variable {α : Type}

def get : Tree α → Nat → Option α
  | .nil, _ => none
  | .leaf x, i => if i == 0 then some x else none
  | .node n l r, i => if i < n then l.get i else r.get (i - n)

def toList : Tree α → List α
  | .nil => []
  | .leaf x => [x]
  | .node _ l r => l.toList ++ r.toList

/-- Every node's count is the true number of leaves on its left. -/
def wf : Tree α → Bool
  | .nil => true
  | .leaf _ => true
  | .node n l r => n == l.toList.length && l.wf && r.wf

/-- In a well-formed tree, position `i` is the `i`-th article in source order. -/
theorem get_eq (t : Tree α) (h : t.wf = true) (i : Nat) : t.get i = t.toList[i]? := by
  induction t generalizing i with
  | nil => rfl
  | leaf x =>
    cases i with
    | zero => rfl
    | succ k => rfl
  | node n l r ihl ihr =>
    have h' : (n == l.toList.length && l.wf && r.wf) = true := h
    rw [Bool.and_eq_true, Bool.and_eq_true] at h'
    have hn : n = l.toList.length := Nat.eq_of_beq_eq_true h'.1.1
    subst hn
    show (if i < l.toList.length then l.get i else r.get (i - l.toList.length)) = (l.toList ++ r.toList)[i]?
    by_cases hi : i < l.toList.length
    · rw [ite_eq_left hi, ihl h'.1.2, List.getElem?_append_left hi]
    · rw [ite_eq_right hi, ihr h'.2, List.getElem?_append_right (Nat.le_of_not_lt hi)]

/-- Build a balanced tree from a list (used by the unit checks below; the
generator writes the same shape out as a literal). -/
def ofList (xs : List α) : Tree α := go xs.length xs
where
  go : Nat → List α → Tree α
    | 0, _ => .nil
    | _ + 1, [] => .nil
    | _ + 1, [x] => .leaf x
    | f + 1, xs => .node (xs.length / 2) (go f (xs.take (xs.length / 2))) (go f (xs.drop (xs.length / 2)))

end Tree

abbrev Act := Tree Article
abbrev Corpus := Tree Act

/-- A citation: `id` names it in the results files, `target` is the index of
the cited act in the corpus, `d` the cited designation, `pos` the claimed
position of `d` in the target act. -/
structure Ref where
  id : Nat
  target : Nat
  d : Desig
  pos : Nat
deriving Repr

def lookup (c : Corpus) (r : Ref) : Option Article :=
  (c.get r.target).bind (fun a => a.get r.pos)

def resolves (c : Corpus) (r : Ref) : Bool :=
  match lookup c r with
  | some a => a.d == r.d
  | none => false

/-- The designation occurs somewhere in the target act. -/
def present (c : Corpus) (r : Ref) : Bool :=
  (((c.get r.target).map Tree.toList).getD []).any (fun a => a.d == r.d)

/-- References whose claimed position fails. -/
def unresolved (c : Corpus) (rs : List Ref) : List Nat :=
  (rs.filter (fun r => !resolves c r)).map Ref.id

/-- References to a designation that does not exist in the target act. -/
def dangling (c : Corpus) (rs : List Ref) : List Nat :=
  (rs.filter (fun r => !resolves c r && !present c r)).map Ref.id

/-- References that resolve to a repealed article. -/
def toRepealed (c : Corpus) (rs : List Ref) : List Nat :=
  (rs.filter (fun r => match lookup c r with
    | some a => a.d == r.d && a.repealed
    | none => false)).map Ref.id

/-- Positions `i` where the designation does not strictly follow the one at
`i - 1`: duplicates and out-of-order articles. -/
def orderBreaks (a : Act) : List Nat :=
  match a.toList with
  | [] => []
  | x :: rest => go 1 x rest
where
  go (i : Nat) (prev : Article) : List Article → List Nat
    | [] => []
    | b :: rest => (if prev.d.lt b.d then [] else [i]) ++ go (i + 1) b rest

/-- The designation an article needs before it: `ter` needs `bis`,
`.2` needs `.1`, `/3` needs `/2`. -/
def Desig.pred? (d : Desig) : Option Desig :=
  if d.slash > 2 then some { d with slash := d.slash - 1 }
  else if d.dot > 1 then some { d with dot := d.dot - 1, slash := 0 }
  else if d.suf > 2 && d.dot == 0 && d.slash == 0 then some { d with suf := d.suf - 1 }
  else none

/-- Positions of articles that need a predecessor designation. -/
def needsPred (a : Act) : List Nat :=
  ((List.range a.toList.length).zip a.toList).filterMap
    (fun (i, x) => if x.d.pred?.isSome then some i else none)

/-- Given witnesses `(i, j)` claiming article `j` is the predecessor of
article `i`, the positions whose claim fails. -/
def gapFaults (a : Act) (w : List (Nat × Nat)) : List Nat :=
  (w.filter (fun (i, j) => match a.get i, a.get j with
    | some x, some y => x.d.pred? != some y.d
    | _, _ => true)).map Prod.fst

/-! ## Unit checks on a toy corpus -/

private def toyAct : Act :=
  .ofList [{ d := { num := 1 } }, { d := { num := 1, suf := 2 } }, { d := { num := 2 }, repealed := true },
    { d := { num := 2, suf := 3 } }, { d := { num := 3 } }]
private def toy : Corpus := .ofList [toyAct]

private def toyRefs : List Ref :=
  [ { id := 0, target := 0, d := { num := 1, suf := 2 }, pos := 1 },  -- ok
    { id := 1, target := 0, d := { num := 2 }, pos := 2 },            -- repealed
    { id := 2, target := 0, d := { num := 9 }, pos := 5 },            -- dangling
    { id := 3, target := 0, d := { num := 3 }, pos := 0 } ]           -- wrong position, exists

example : unresolved toy toyRefs = [2, 3] := by decide
example : dangling toy toyRefs = [2] := by decide
example : toRepealed toy toyRefs = [1] := by decide
example : orderBreaks toyAct = [] := by decide
example : orderBreaks (.ofList [{ d := { num := 5 } }, { d := { num := 5 } }]) = [1] := by decide
example : needsPred toyAct = [3] := by decide
example : gapFaults toyAct [(3, 2)] = [3] := by decide
example : gapFaults (.ofList [{ d := { num := 2, suf := 2 } }, { d := { num := 2, suf := 3 } }]) [(1, 0)] = [] := by decide
-- the tree keeps source order, and positions agree with it
example : toyAct.wf = true := by decide
example : toyAct.get 3 = some { d := { num := 2, suf := 3 } } := by decide
example : toyAct.get 5 = none := by decide
example : (toyAct.toList.map (·.d.num)) = [1, 1, 2, 2, 3] := by decide

end ItLaw
