import ItLaw.Checks.Commi

/-!
# Comma checks in pieces

A comma check over two joined lists of references is the join of the checks
over each list. The state shards use this to check a long list of comma
references (a budget law is cited by more than a thousand of them) piece by
piece: the kernel then holds one piece at a time in memory, and the theorem
over the whole list follows from the pieces.
-/
namespace ItLaw.Checks

open ItLaw

theorem missingComma_append (c : Corpus) (t : CommaTables) (a b : List CommaRef) :
    missingComma c t (a ++ b) = missingComma c t a ++ missingComma c t b := by
  simp only [missingComma, List.filter_append, List.map_append]

theorem toRepealedComma_append (c : Corpus) (t : CommaTables) (a b : List CommaRef) :
    toRepealedComma c t (a ++ b) = toRepealedComma c t a ++ toRepealedComma c t b := by
  simp only [toRepealedComma, List.filter_append, List.map_append]

end ItLaw.Checks
