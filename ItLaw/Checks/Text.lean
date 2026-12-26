import ItLaw.Basic

/-!
# Text checks: dates, deadlines, repeated words and groups of words

The generator hands the kernel every candidate it finds in the text, with the
characters it read (as Unicode code points, which the kernel compares with
machine arithmetic). The definitions below decide which candidates are
faults; each generated shard proves the exact list with `decide +kernel`.

* A **date** is impossible when its day does not exist in its month: 31 April,
  30 February, 29 February of a year that is not a leap year. A date written
  without a year may be 29 February.
* A **deadline** ("entro il 31 dicembre 2005" in a clause that sets an
  obligation) had already passed at publication when it falls before the
  act's own date: any passage of an act, original or inserted later, was
  published on or after that date.
* A **repeated word** is the same word twice with only spaces between (letter
  case aside), at least two letters long, and neither an Italian
  reduplication ("via via") nor a repeated fraction ordinal ("il terzo terzo",
  the third third).
* A **repeated group** is the same two words or more twice ("basata su un su un sistema"), or one
  word with an apostrophe ("l'ufficio l'ufficio"), with only spaces between, and not a phrase that
  repeats a word on purpose ("a mano a mano").
-/
namespace ItLaw.Checks

/-! ## Characters -/

/-- Lower case for the Latin-1 letters the extractor reads (A-Z, À-Þ but ×). -/
def isUpper (c : Nat) : Bool := (65 ≤ c && c ≤ 90) || (192 ≤ c && c ≤ 222 && c != 215)

def lowerCp (c : Nat) : Nat :=
  if isUpper c then c + 32 else c

def lower (w : List Nat) : List Nat := w.map lowerCp

def isSpace (c : Nat) : Bool := c == 32 || c == 9 || c == 160

def isDigit (c : Nat) : Bool := 48 ≤ c && c ≤ 57

/-- The value of a string of decimal digits (0 for anything else). -/
def digitsVal (w : List Nat) : Nat :=
  if w.all isDigit then w.foldl (fun n c => 10 * n + (c - 48)) 0 else 0

/-! ## Dates -/

def leap (y : Nat) : Bool := y % 4 == 0 && (y % 100 != 0 || y % 400 == 0)

/-- Days in month `m`; with no year, February may have 29. -/
def daysIn (y : Option Nat) (m : Nat) : Nat :=
  match m with
  | 1 => 31 | 2 => (match y with | some y => if leap y then 29 else 28 | none => 29)
  | 3 => 31 | 4 => 30 | 5 => 31 | 6 => 30 | 7 => 31 | 8 => 31
  | 9 => 30 | 10 => 31 | 11 => 30 | 12 => 31 | _ => 0

/-- The Italian month names, lower case, as code points (`monthNames_spell`
checks the spelling). -/
def monthNames : List (List Nat) :=
  [[103, 101, 110, 110, 97, 105, 111],
   [102, 101, 98, 98, 114, 97, 105, 111],
   [109, 97, 114, 122, 111],
   [97, 112, 114, 105, 108, 101],
   [109, 97, 103, 103, 105, 111],
   [103, 105, 117, 103, 110, 111],
   [108, 117, 103, 108, 105, 111],
   [97, 103, 111, 115, 116, 111],
   [115, 101, 116, 116, 101, 109, 98, 114, 101],
   [111, 116, 116, 111, 98, 114, 101],
   [110, 111, 118, 101, 109, 98, 114, 101],
   [100, 105, 99, 101, 109, 98, 114, 101]]

theorem monthNames_spell : monthNames =
    [['g', 'e', 'n', 'n', 'a', 'i', 'o'],
     ['f', 'e', 'b', 'b', 'r', 'a', 'i', 'o'],
     ['m', 'a', 'r', 'z', 'o'],
     ['a', 'p', 'r', 'i', 'l', 'e'],
     ['m', 'a', 'g', 'g', 'i', 'o'],
     ['g', 'i', 'u', 'g', 'n', 'o'],
     ['l', 'u', 'g', 'l', 'i', 'o'],
     ['a', 'g', 'o', 's', 't', 'o'],
     ['s', 'e', 't', 't', 'e', 'm', 'b', 'r', 'e'],
     ['o', 't', 't', 'o', 'b', 'r', 'e'],
     ['n', 'o', 'v', 'e', 'm', 'b', 'r', 'e'],
     ['d', 'i', 'c', 'e', 'm', 'b', 'r', 'e']].map (·.map Char.toNat) := by
  decide +kernel

def indexIn (w : List Nat) : List (List Nat) → Nat → Nat
  | [], _ => 0
  | x :: xs, i => if x == w then i else indexIn w xs (i + 1)

/-- The month a word names: a month name in any letter case, or a number
written in digits ("04"); 0 when it is neither. -/
def monthOf (w : List Nat) : Nat :=
  if w.all isDigit then digitsVal w else indexIn (lower w) monthNames 1

/-- A date as the text writes it: day, the month word, the year if any. -/
structure DateMention where
  id : Nat
  day : Nat
  month : List Nat
  year : Option Nat
deriving Repr

def DateMention.valid (x : DateMention) : Bool :=
  let m := monthOf x.month
  1 ≤ m && m ≤ 12 && 1 ≤ x.day && x.day ≤ daysIn x.year m

def impossibleDates (xs : List DateMention) : List Nat :=
  (xs.filter (fun x => !x.valid)).map DateMention.id

/-! ## Deadlines -/

structure Date where
  y : Nat
  m : Nat
  d : Nat
deriving DecidableEq, Repr

def Date.lt (a b : Date) : Bool :=
  a.y < b.y || (a.y == b.y && (a.m < b.m || (a.m == b.m && a.d < b.d)))

/-- A deadline in the text and the date of the act that contains it. -/
structure Deadline where
  id : Nat
  due : DateMention
  actDate : Date
deriving Repr

def Deadline.dueDate (x : Deadline) : Date := ⟨x.due.year.getD 0, monthOf x.due.month, x.due.day⟩

def expiredAtPublication (xs : List Deadline) : List Nat :=
  (xs.filter (fun x => x.due.valid && x.due.year.isSome && x.dueDate.lt x.actDate)).map Deadline.id

/-! ## Repeated words -/

def reduplications : List (List Nat) :=
  [[118, 105, 97], [112, 105, 97, 110, 111], [112, 97, 115, 115, 111], [99, 111, 115, 236],
   [99, 111, 115, 105], [113, 117, 97, 115, 105], [97, 112, 112, 101, 110, 97],
   [112, 111, 99, 111], [98, 101, 110, 101], [112, 105, 97, 110]]

theorem reduplications_spell : reduplications =
    [['v', 'i', 'a'],
     ['p', 'i', 'a', 'n', 'o'],
     ['p', 'a', 's', 's', 'o'],
     ['c', 'o', 's', 'ì'],
     ['c', 'o', 's', 'i'],
     ['q', 'u', 'a', 's', 'i'],
     ['a', 'p', 'p', 'e', 'n', 'a'],
     ['p', 'o', 'c', 'o'],
     ['b', 'e', 'n', 'e'],
     ['p', 'i', 'a', 'n']].map (·.map Char.toNat) := by
  decide +kernel

def fractions : List (List Nat) :=
  [[116, 101, 114, 122, 111], [116, 101, 114, 122, 105], [113, 117, 97, 114, 116, 111],
   [113, 117, 97, 114, 116, 105], [113, 117, 105, 110, 116, 111], [113, 117, 105, 110, 116, 105],
   [115, 101, 115, 116, 111], [115, 101, 115, 116, 105], [115, 101, 116, 116, 105, 109, 111],
   [115, 101, 116, 116, 105, 109, 105], [111, 116, 116, 97, 118, 111], [111, 116, 116, 97, 118, 105],
   [110, 111, 110, 111], [110, 111, 110, 105], [100, 101, 99, 105, 109, 111],
   [100, 101, 99, 105, 109, 105]]

theorem fractions_spell : fractions =
    [['t', 'e', 'r', 'z', 'o'],
     ['t', 'e', 'r', 'z', 'i'],
     ['q', 'u', 'a', 'r', 't', 'o'],
     ['q', 'u', 'a', 'r', 't', 'i'],
     ['q', 'u', 'i', 'n', 't', 'o'],
     ['q', 'u', 'i', 'n', 't', 'i'],
     ['s', 'e', 's', 't', 'o'],
     ['s', 'e', 's', 't', 'i'],
     ['s', 'e', 't', 't', 'i', 'm', 'o'],
     ['s', 'e', 't', 't', 'i', 'm', 'i'],
     ['o', 't', 't', 'a', 'v', 'o'],
     ['o', 't', 't', 'a', 'v', 'i'],
     ['n', 'o', 'n', 'o'],
     ['n', 'o', 'n', 'i'],
     ['d', 'e', 'c', 'i', 'm', 'o'],
     ['d', 'e', 'c', 'i', 'm', 'i']].map (·.map Char.toNat) := by
  decide +kernel

/-- A feminine adjective that is also a verb in the third person: "la funzione pubblica
pubblica l'elenco" is an adjective, then the verb. -/
def adjectiveVerbs : List (List Nat) :=
  [[112, 117, 98, 98, 108, 105, 99, 97], [115, 112, 101, 99, 105, 102, 105, 99, 97]]

theorem adjectiveVerbs_spell : adjectiveVerbs =
    [['p', 'u', 'b', 'b', 'l', 'i', 'c', 'a'],
     ['s', 'p', 'e', 'c', 'i', 'f', 'i', 'c', 'a']].map (·.map Char.toNat) := by
  decide +kernel

/-- Two words and what separates them, exactly as in the text. -/
structure Repeat where
  id : Nat
  w1 : List Nat
  sep : List Nat
  w2 : List Nat
deriving Repr

/-- Starts with a capital. -/
def capital (w : List Nat) : Bool := match w with
  | c :: _ => isUpper c
  | [] => false

/-- The same word twice, separated only by spaces; not an idiom ("via via"), not a
fraction ("il terzo terzo"), not an adjective followed by the same verb ("pubblica
pubblica"), and not a lower-case word followed by a capital (a new rubric or sentence
whose full stop is missing: "della consegna Consegna temporanea"). -/
def Repeat.fault (r : Repeat) : Bool :=
  let a := lower r.w1
  a == lower r.w2 && 2 ≤ a.length && r.sep.all isSpace &&
    !(reduplications.contains a) && !(fractions.contains a) && !(adjectiveVerbs.contains a) &&
    !(capital r.w2 && !capital r.w1)

def repeatedWords (rs : List Repeat) : List Nat :=
  (rs.filter Repeat.fault).map Repeat.id

/-! ## Repeated groups of words -/

/-- An apostrophe, straight or curly. -/
def isApostrophe (c : Nat) : Bool := c == 39 || c == 8217

/-- The words of a group: what stands between its spaces. -/
def wordsOf (s : List Nat) : List (List Nat) :=
  (s.foldr (fun c ws => if isSpace c then [] :: ws else match ws with
    | w :: rest => (c :: w) :: rest
    | [] => [[c]]) [[]]).filter (!·.isEmpty)

/-- The noun of a phrase that repeats it on purpose: "a mano a mano", "di volta in volta",
"caso per caso". -/
def distributives : List (List Nat) :=
  [[109, 97, 110, 111], [112, 111, 99, 111], [117, 110, 111], [117, 110, 97], [100, 117, 101],
   [116, 114, 101], [113, 117, 97, 116, 116, 114, 111], [99, 105, 110, 113, 117, 101],
   [115, 101, 105], [100, 105, 101, 99, 105], [103, 114, 97, 100, 111],
   [103, 111, 99, 99, 105, 97], [99, 111, 114, 112, 111], [102, 97, 99, 99, 105, 97],
   [118, 111, 108, 116, 97], [97, 110, 110, 111], [97, 110, 110, 105], [109, 101, 115, 101],
   [109, 101, 115, 105], [103, 105, 111, 114, 110, 111], [103, 105, 111, 114, 110, 105],
   [111, 114, 97], [99, 97, 115, 111], [116, 101, 109, 112, 111], [116, 97, 110, 116, 111],
   [99, 101, 110, 116, 111], [112, 111, 110, 116, 101], [114, 117, 111, 108, 111]]

theorem distributives_spell : distributives =
    [['m', 'a', 'n', 'o'],
     ['p', 'o', 'c', 'o'],
     ['u', 'n', 'o'],
     ['u', 'n', 'a'],
     ['d', 'u', 'e'],
     ['t', 'r', 'e'],
     ['q', 'u', 'a', 't', 't', 'r', 'o'],
     ['c', 'i', 'n', 'q', 'u', 'e'],
     ['s', 'e', 'i'],
     ['d', 'i', 'e', 'c', 'i'],
     ['g', 'r', 'a', 'd', 'o'],
     ['g', 'o', 'c', 'c', 'i', 'a'],
     ['c', 'o', 'r', 'p', 'o'],
     ['f', 'a', 'c', 'c', 'i', 'a'],
     ['v', 'o', 'l', 't', 'a'],
     ['a', 'n', 'n', 'o'],
     ['a', 'n', 'n', 'i'],
     ['m', 'e', 's', 'e'],
     ['m', 'e', 's', 'i'],
     ['g', 'i', 'o', 'r', 'n', 'o'],
     ['g', 'i', 'o', 'r', 'n', 'i'],
     ['o', 'r', 'a'],
     ['c', 'a', 's', 'o'],
     ['t', 'e', 'm', 'p', 'o'],
     ['t', 'a', 'n', 't', 'o'],
     ['c', 'e', 'n', 't', 'o'],
     ['p', 'o', 'n', 't', 'e'],
     ['r', 'u', 'o', 'l', 'o']].map (·.map Char.toNat) := by
  decide +kernel

/-- What such a phrase opens with: "a mano a mano", "ad uno ad uno". -/
def toWords : List (List Nat) :=
  [[97], [97, 100]]

theorem toWords_spell : toWords =
    [['a'],
     ['a', 'd']].map (·.map Char.toNat) := by
  decide +kernel

/-- What joins its two halves: "volta in volta in rapporto", "in 5 in 5 chilometri". -/
def linkWords : List (List Nat) :=
  [[97], [97, 100], [105, 110], [112, 101, 114]]

theorem linkWords_spell : linkWords =
    [['a'],
     ['a', 'd'],
     ['i', 'n'],
     ['p', 'e', 'r']].map (·.map Char.toNat) := by
  decide +kernel

/-- Who can have one of his own kind: "Obbligazione del fideiussore del fideiussore" (Codice civile,
art. 1948). -/
def chained : List (List Nat) :=
  [[102, 105, 100, 101, 105, 117, 115, 115, 111, 114, 101]]

theorem chained_spell : chained =
    [['f', 'i', 'd', 'e', 'i', 'u', 's', 's', 'o', 'r', 'e']].map (·.map Char.toNat) := by
  decide +kernel

/-- A thing that is not what it is called: "i tessuti non tessuti non possono" (nonwovens). -/
def negated : List (List Nat) :=
  [[116, 101, 115, 115, 117, 116, 105], [116, 101, 115, 115, 117, 116, 111]]

theorem negated_spell : negated =
    [['t', 'e', 's', 's', 'u', 't', 'i'],
     ['t', 'e', 's', 's', 'u', 't', 'o']].map (·.map Char.toNat) := by
  decide +kernel

/-- A group that its phrase repeats on purpose: "a mano (a mano)", "volta in (volta in)",
"tre mesi in (tre mesi in)", "in 5 (in 5)", "del fideiussore (del fideiussore)",
"tessuti non (tessuti non)". The words are in lower case. -/
def distributive (ws : List (List Nat)) : Bool := match ws with
  | [a, b] => (toWords.contains a && distributives.contains b) ||
      (distributives.contains a && linkWords.contains b) || (linkWords.contains a && b.all isDigit) ||
      (a == [100, 101, 108] && chained.contains b) || (negated.contains a && b == [110, 111, 110])
  | [_, b, c] => distributives.contains b && linkWords.contains c
  | _ => false

/-- The same group of words twice, separated only by spaces: two words or more, or one with an
apostrophe ("l'ufficio l'ufficio"; `Repeat.fault` reads the other single words). No word takes a
capital only the second time ("la capitaneria di porto di Porto Torres"), and the group is not one
that its phrase repeats on purpose. -/
def Repeat.groupFault (r : Repeat) : Bool :=
  let a := wordsOf r.w1
  let b := wordsOf r.w2
  a.map lower == b.map lower && (2 ≤ a.length || a.any (·.any isApostrophe)) &&
    !r.sep.isEmpty && r.sep.all isSpace &&
    !((a.zip b).any fun (x, y) => capital y && !capital x) && !distributive (a.map lower)

def repeatedGroups (rs : List Repeat) : List Nat :=
  (rs.filter Repeat.groupFault).map Repeat.id

/-! ## Unit checks -/

private def cp (s : String) : List Nat := s.toList.map Char.toNat

example : monthOf (cp "Aprile") = 4 := by decide +kernel
example : monthOf (cp "04") = 4 := by decide +kernel
example : impossibleDates
    [⟨0, 31, cp "aprile", some 1990⟩, ⟨1, 30, cp "febbraio", none⟩, ⟨2, 29, cp "febbraio", none⟩,
     ⟨3, 29, cp "febbraio", some 1900⟩, ⟨4, 29, cp "febbraio", some 2000⟩, ⟨5, 31, cp "04", some 2001⟩,
     ⟨6, 1, cp "gennaio", some 2000⟩] = [0, 1, 3, 5] := by decide +kernel
example : expiredAtPublication
    [⟨0, ⟨0, 31, cp "dicembre", some 2005⟩, ⟨2006, 4, 3⟩⟩,
     ⟨1, ⟨1, 31, cp "dicembre", some 2006⟩, ⟨2006, 4, 3⟩⟩,
     ⟨2, ⟨2, 3, cp "aprile", some 2006⟩, ⟨2006, 4, 3⟩⟩] = [0] := by decide +kernel
example : repeatedWords
    [⟨0, cp "anche", cp " ", cp "anche"⟩, ⟨1, cp "Il", cp " ", cp "il"⟩, ⟨2, cp "via", cp " ", cp "via"⟩,
     ⟨3, cp "terzo", cp " ", cp "terzo"⟩, ⟨4, cp "e", cp " ", cp "e"⟩, ⟨5, cp "di", cp ", ", cp "di"⟩,
     ⟨6, cp "Misure", cp "\n", cp "misure"⟩, ⟨7, cp "consegna", cp " ", cp "Consegna"⟩,
     ⟨8, cp "DEL", cp " ", cp "DEL"⟩, ⟨9, cp "pubblica", cp " ", cp "pubblica"⟩] = [0, 1, 8] := by
  decide +kernel
example : wordsOf (cp " su  un ") = [cp "su", cp "un"] := by decide +kernel
example : repeatedGroups
    [⟨0, cp "su un", cp " ", cp "su un"⟩, ⟨1, cp "Per la", cp "  ", cp "per la"⟩, ⟨2, cp "e'", cp " ", cp "e'"⟩,
     ⟨3, cp "su un", cp ", ", cp "su un"⟩, ⟨4, cp "su un", cp "", cp "su un"⟩, ⟨5, cp "anni", cp " ", cp "anni"⟩,
     ⟨6, cp "di porto", cp " ", cp "di Porto"⟩, ⟨7, cp "a mano", cp " ", cp "a mano"⟩,
     ⟨8, cp "volta in", cp " ", cp "volta in"⟩, ⟨9, cp "tre mesi in", cp " ", cp "tre mesi in"⟩,
     ⟨10, cp "in 5", cp " ", cp "in 5"⟩, ⟨11, cp "legge 25", cp " ", cp "legge 25"⟩,
     ⟨12, cp "del fideiussore", cp " ", cp "del fideiussore"⟩, ⟨13, cp "tessuti non", cp " ", cp "tessuti non"⟩,
     ⟨14, cp "e non", cp " ", cp "e non"⟩, ⟨15, cp "su un", cp " ", cp "su una"⟩] = [0, 1, 2, 11, 14] := by
  decide +kernel

end ItLaw.Checks
