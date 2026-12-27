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

/-! ## An act that does not exist

A citation may name a number and year under which the source holds no act. That alone does not show
that there is none: the source may lack it. It does where no act of the type can have been numbered
in that year, or where the source holds the year's series and the number is beyond its last. -/

/-- The first year in which an act of the type can have been numbered. The first bulletins that
number laws and decrees are Napoleonic, and the kingdom of Sardinia, whose acts Normattiva does not
hold, kept one until 1861; a decree-law, or a decree with the force of law, supposes a parliament
(the Statuto of 1848); the first President of the Republic took office in 1948. -/
def Kind.since (k : Kind) : Nat := match k.family with
  | .dpr => 1948
  | .decretoLegge | .decretoLegislativo => 1848
  | _ => 1800

/-- A citation under whose number and year the source holds no act, with what it holds of that
year's series: the last number (0 for none), and how many of the numbers below it are missing. -/
structure Unheld where
  id : Nat
  cited : ActId
  highest : Nat
  missing : Nat
  deriving DecidableEq, Repr

inductive Lack where
  | year | number
  deriving DecidableEq, Repr

/-- Why no act has the number and year. The number is beyond the last of the year's series where it
is beyond the last the source holds, by more than ten for each number the source lacks below it: a
year held in full has its last number, one with gaps may lack the last ones too. The last year the
source reaches is not over, so the last number held in it says nothing. -/
def Unheld.lack (lastYear : Nat) (u : Unheld) : Option Lack :=
  if u.cited.year < u.cited.kind.since || lastYear < u.cited.year then some .year
  else if u.cited.year < lastYear && u.highest != 0 && u.highest + 10 * u.missing < u.cited.number then some .number
  else none

/-- The citations that name no act, with why; `lastYear` is the last year the source reaches. -/
def noSuchAct (lastYear : Nat) (us : List Unheld) : List (Nat × Lack) :=
  us.filterMap fun u => (u.lack lastYear).map (u.id, ·)

/-! ## Unit checks -/

example : noSuchAct 2026
    [⟨0, ⟨.legge, 1990, 6, 26, 1651⟩, 461, 0⟩, ⟨1, ⟨.legge, 1990, 6, 26, 461⟩, 461, 0⟩,
     ⟨2, ⟨.regioDecreto, 1940, 10, 26, 2096⟩, 2073, 9⟩, ⟨3, ⟨.regioDecreto, 1940, 10, 26, 2164⟩, 2073, 9⟩,
     ⟨4, ⟨.legge, 1859, 11, 13, 3725⟩, 0, 0⟩, ⟨5, ⟨.legge, 1038, 4, 7, 473⟩, 0, 0⟩,
     ⟨6, ⟨.dpr, 1863, 2, 4, 36⟩, 1628, 669⟩, ⟨7, ⟨.regioDecretoLegge, 1834, 7, 20, 1404⟩, 0, 0⟩,
     ⟨8, ⟨.legge, 2041, 12, 28, 448⟩, 0, 0⟩, ⟨9, ⟨.legge, 2026, 8, 7, 5000⟩, 148, 0⟩]
    = [(0, .number), (3, .number), (5, .year), (6, .year), (7, .year), (8, .year)] := by decide +kernel

end ItLaw.Checks
