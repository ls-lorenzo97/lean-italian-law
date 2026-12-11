/-!
# Forced heirship (successione necessaria), artt. 536-544 c.c.

Shares reserved to the spouse, the children and the ascendants, in twelfths
of the estate. Each row of `rules` quotes the article it comes from;
`tools/check_quotes.py` checks every quote against Normattiva's text, and
`rules_agree` proves the functions below give exactly the quoted shares.
Not modelled: art. 540 second paragraph (rights of habitation and use),
art. 548 (separated spouse), representation (art. 536 third paragraph).
-/
namespace ItLaw.Legittima

inductive Kids | none | one | many
deriving DecidableEq, Repr

/-- Who survives the deceased. -/
structure Family where
  spouse : Bool
  kids : Kids
  ascendants : Bool
deriving DecidableEq, Repr

/-- Share reserved to the children together (artt. 537, 542). -/
def reservedKids : Family → Nat
  | ⟨false, .one, _⟩ => 6
  | ⟨false, .many, _⟩ => 8
  | ⟨true, .one, _⟩ => 4
  | ⟨true, .many, _⟩ => 6
  | ⟨_, .none, _⟩ => 0

/-- Share reserved to the spouse (artt. 540, 542, 544). -/
def reservedSpouse : Family → Nat
  | ⟨false, _, _⟩ => 0
  | ⟨true, .none, _⟩ => 6
  | ⟨true, .one, _⟩ => 4
  | ⟨true, .many, _⟩ => 3

/-- Share reserved to the ascendants together (artt. 538, 544): only when
there are no children. -/
def reservedAsc : Family → Nat
  | ⟨_, .one, _⟩ | ⟨_, .many, _⟩ => 0
  | ⟨_, .none, false⟩ => 0
  | ⟨false, .none, true⟩ => 4
  | ⟨true, .none, true⟩ => 3

def total (f : Family) : Nat := reservedKids f + reservedSpouse f + reservedAsc f

/-- The quota disponibile: what the deceased could freely give away. -/
def disponibile (f : Family) : Nat := 12 - total f

structure Rule where
  article : String
  family : Family
  kids : Nat
  spouse : Nat
  asc : Nat
  quote : String

def rules : List Rule := [
  { article := "537", family := ⟨false, .one, false⟩, kids := 6, spouse := 0, asc := 0,
    quote := "a questi e' riservata la meta' del patrimonio" },
  { article := "537", family := ⟨false, .many, false⟩, kids := 8, spouse := 0, asc := 0,
    quote := "Se i figli sono piu', e' loro riservata la quota dei due terzi" },
  { article := "538", family := ⟨false, .none, true⟩, kids := 0, spouse := 0, asc := 4,
    quote := "a favore di questi e' riservato un terzo del patrimonio" },
  { article := "540", family := ⟨true, .none, false⟩, kids := 0, spouse := 6, asc := 0,
    quote := "A favore del coniuge e' riservata la meta' del patrimonio dell'altro coniuge" },
  { article := "542", family := ⟨true, .one, false⟩, kids := 4, spouse := 4, asc := 0,
    quote := "a quest'ultimo e' riservato un terzo del patrimonio ed un altro terzo spetta al coniuge" },
  { article := "542", family := ⟨true, .many, false⟩, kids := 6, spouse := 3, asc := 0,
    quote := "ad essi e' complessivamente riservata la meta' del patrimonio e al coniuge spetta un quarto del patrimonio del defunto" },
  { article := "544", family := ⟨true, .none, true⟩, kids := 0, spouse := 6, asc := 3,
    quote := "a quest'ultimo e' riservata la meta' del patrimonio, ed agli ascendenti un quarto" }
]

/-- The functions give exactly the shares quoted from the code. -/
theorem rules_agree :
    rules.all (fun r => reservedKids r.family == r.kids && reservedSpouse r.family == r.spouse &&
      reservedAsc r.family == r.asc) = true := by decide

/-- Ascendants alongside children: the children exclude them (art. 538, "se chi muore non lascia figli"). -/
theorem kids_exclude_ascendants (s : Bool) (k : Kids) (h : k ≠ .none) :
    reservedAsc ⟨s, k, true⟩ = 0 := by
  cases s <;> cases k <;> simp_all [reservedAsc]

/-- The reserved shares never exceed the estate. -/
theorem total_le_whole (f : Family) : total f ≤ 12 := by
  obtain ⟨s, k, a⟩ := f
  cases s <;> cases k <;> cases a <;> decide

/-- The testator can always freely dispose of at least a quarter. -/
theorem disponibile_ge_quarter (f : Family) : 3 ≤ disponibile f := by
  obtain ⟨s, k, a⟩ := f
  cases s <;> cases k <;> cases a <;> decide

/-- ... and the quarter is reached: spouse and two or more children. -/
theorem quarter_attained : disponibile ⟨true, .many, false⟩ = 3 := by decide

/-- A spouse with ascendants also leaves exactly a quarter free (art. 544). -/
theorem quarter_attained_asc : disponibile ⟨true, .none, true⟩ = 3 := by decide

/-- With no spouse, children or ascendants everything is disposable. -/
theorem nobody_all_free (a : Bool) (h : a = false) : disponibile ⟨false, .none, a⟩ = 12 := by
  subst h; decide

end ItLaw.Legittima
