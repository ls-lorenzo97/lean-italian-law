import ItLaw.Basic

/-!
# The identity of a cited act

A citation names an act by type, date and number ("legge 28 marzo 1983, n. 78"). The
official collection (*Raccolta ufficiale degli atti normativi*) numbers acts in one series
per year, laws, decree-laws, legislative decrees and regulations alike, so number and year
name one act. That uniqueness is the one assumption here; for each citation the generator
records how many acts its source holds under the number and year (Normattiva's search for
the acts the codes cite, the index of every state act for state law), and the premise below
requires exactly one.

The generator reads the citation's identity from its words and the identity of the act
Normattiva holds under that number and year from its URN. The
citation's details are wrong where the two differ: the **type** (up to the royal and
lieutenancy variants a citation may drop, as "decreto-legge" for a *regio decreto-legge*)
or the **date** (day and month; a citation without a date has no date to be wrong).
-/
namespace ItLaw.Checks

/-- The types a citation names, and `other` for a type the collection holds that no citation
read here names (a ministerial regulation, a decree of the provisional Head of State). -/
inductive Kind where
  | legge | leggeCostituzionale | decretoLegge | decretoLegislativo | dpr | dpcm
  | regioDecreto | regioDecretoLegge | regioDecretoLegislativo
  | decretoLegislativoLuogotenenziale | decretoLeggeLuogotenenziale | decretoLuogotenenziale
  | decretoLegislativoCps | other
  deriving DecidableEq, Repr

/-- The type a citation may name instead: a regio decreto-legge is a decreto-legge. -/
def Kind.family : Kind → Kind
  | .regioDecretoLegge => .decretoLegge
  | .decretoLeggeLuogotenenziale => .decretoLegge
  | .regioDecretoLegislativo => .decretoLegislativo
  | .decretoLegislativoLuogotenenziale => .decretoLegislativo
  | .decretoLegislativoCps => .decretoLegislativo
  | .decretoLuogotenenziale => .regioDecreto
  | k => k

/-- An act's identity; `month = 0` when a citation gives no date. -/
structure ActId where
  kind : Kind
  year : Nat
  month : Nat
  day : Nat
  number : Nat
  deriving DecidableEq, Repr

/-- One citation's act as its words give it, the act Normattiva holds under its number and
year, and how many acts the source holds there. -/
structure Named where
  id : Nat
  cited : ActId
  held : ActId
  hits : Nat
  deriving DecidableEq, Repr

inductive Mismatch where
  | type | date
  deriving DecidableEq, Repr

/-- The premise: one act under the number and year, and it is the held one. -/
def Named.sameSlot (n : Named) : Bool :=
  n.hits == 1 && n.cited.number == n.held.number && n.cited.year == n.held.year

def Named.mismatches (n : Named) : List Mismatch :=
  (if n.cited.kind.family == n.held.kind.family then [] else [.type]) ++
  (if n.cited.month == 0 || (n.cited.month == n.held.month && n.cited.day == n.held.day) then [] else [.date])

/-- The citations whose details are wrong, with what is wrong. -/
def wrongDetails (ns : List Named) : List (Nat × List Mismatch) :=
  ns.filterMap fun n => if n.sameSlot && !n.mismatches.isEmpty then some (n.id, n.mismatches) else none

end ItLaw.Checks
