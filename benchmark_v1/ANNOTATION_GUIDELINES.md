# Benchmark v1 — Annotation Guidelines

**Status:** Draft v1, for independent human review. **No pre-existing annotation is automatically ground truth.**

## Purpose and unit of evaluation

The initial task is to extract five fields (`document_type`, `issuing_authority`, `recipient`, `contractor`, `contractor_tax_id`) from Greek public-administration and procurement PDFs. Use **document-level** labels for the primary benchmark: review the **entire PDF** before deciding a field is absent. A page-level annotation is permissible only when `scope="page"`, `page_number` is specified, and the metric is explicitly page-level; do not pool page- and document-level scores. Keep documents used during development/tuning in `dev`; select distinct unseen PDFs for `test` **before** running systems or viewing their predictions. A document and all its pages belong to the same split. Record the original PDF SHA-256 to detect duplicates.

## Field definitions

- `document_type`: semantic type of the **current document** (e.g., `award_decision`, `invitation`, `other`, `uncertain_type`). A reference to an older award/invitation does not change the current document's type. The `value` is the canonical category. Record the source wording in evidence.
- `issuing_authority`: organization responsible for issuing this document, not every superior ministry or department in its letterhead. Choose the narrowest issuing organization clearly supported by title/signature/operative text; preserve its legal name, normalize whitespace only. Disputed granularity => `uncertain` with notes.
- `recipient`: explicitly addressed person/organization for the current document (e.g., `ΠΡΟΣ`). Multiple independent recipients are **not** silently compressed into one value: mark `uncertain` and record the list in `notes` until a multi-value schema is adopted. Do not infer recipient from bidders or copied parties.
- `contractor`: a natural or legal person explicitly awarded goods/works/services **or** a performing counterparty of a concluded work/service contract evidenced in the annotated scope. Record individual service providers (e.g. concluded trainer work contracts) as contractor, with role type noted. An invitee, candidate, prior contractor, or merely mentioned firm is not automatically the selected contractor. Normalize only insignificant whitespace/typography; preserve entity spelling. This is a benchmark operational definition, not a legal reclassification of contract types.
- `contractor_tax_id`: tax ID linked to the awarded contractor, not any unrelated AFM in the PDF. Preserve digits and leading zeroes as a string. Do not infer a missing AFM from external lookup.

## Status and evidence

- `present`: unequivocally supported by the document. Provide nonempty `value` and at least one exact **source excerpt**, one-based `page`, and `source_kind` (`digital`, `ocr`, `visual`). The excerpt should reproduce the source, not the model's explanation. If source extraction has encoding corruption, cite the visual passage and mark `source_kind="visual"` after opening the PDF.
- `not_present`: after reviewing the **entire agreed scope**, the field is genuinely absent or not established by this document. `value=null`, `evidence=[]`; include a concise review note describing what was checked. For an invitation with no award, `contractor=not_present` is reasonable when the whole document has been inspected. A figure appearing in a budget is not the contract award amount.
- `uncertain`: cannot reliably decide due to poor legibility, genuine ambiguity, conflicting mentions, or unresolved annotation policy. `value=null`; evidence may be supplied. Do **not** use `not_present` as a proxy for failed extraction.
- A field is **not human-verified** until a reviewer has checked the original PDF, including its visual appearance for ambiguous passages. Automated lexical matches are diagnostic only. `review.status` is `pending`, `verified`, or `rejected`; initial templates must remain `pending`.

## Optional financial roles (record separately, not in five-field primary scores)

- `awarded_total_amount`: amount awarded by the operative decision, inclusive/exclusive VAT as stated (capture VAT treatment). Distinguish from `estimated_budget`.
- `estimated_budget`: pre-award budget or authorized credit.
- `unit_rate`: cost per trip/item/service unit, with unit and VAT treatment.
- `performance_guarantee`: required guarantee, not a payment or award.
- `vat_rate`: numeric percentage only if stated unambiguously, never infer merely from 'VAT included'.

Each financial observation uses an `amount` decimal string, `currency="EUR"` if explicit, `vat_treatment` (`inclusive`, `exclusive`, `unspecified`), `unit` when relevant, and source evidence. Financial roles are **observations** and not part of the primary 5-field metrics in v1.

## Evidence quality and comparison rules

- Preserve source page numbering (1-based). Verify the exact passage visually when PDF text extraction is damaged. Do not rewrite corrupted extracted text into a claimed exact quote.
- Score `status` separately from value. For present fields, compare tax IDs with exact string match (after removing separators only per a documented rule); category labels exactly; organization/person names with a **declared** conservative normalization (Unicode NFC, casefold, whitespace, optional punctuation sensitivity). Report strict exact match as well as normalized match. Do not allow fuzzy matching alone to count as truth.
- Only `review.status="verified"` and split `test` documents count toward final held-out benchmark accuracy. Report per-field and micro/macro measures, missingness, abstention (`uncertain`) and evidence support separately. Include per-strategy runtime and tokens/cost if collected. One page or one example is not evidence of general superiority.

## Review workflow

1. Register filename, SHA-256, page count, and split; deduplicate by hash and similar source metadata.
2. Annotate **without seeing model predictions**. Read the whole document for document-level absence decisions.
3. Capture field value, status, exact excerpt, source page, and a short note for contested semantics.
4. A reviewer opens the original PDF and checks every positive excerpt and each negative decision across the scope.
5. On dispute, store the disagreement and adjudication before marking `verified`. Do not overwrite legacy source annotations; create versioned canonical records.
6. Run `scripts/validate_annotations.py` and freeze a benchmark manifest before model comparisons.

## Findings from development documents — provisional, NOT held-out scores

- `doc_001` (`data/raw/doc_1_digital.pdf`): operative award text on page 2 names `ΚΛΕΙΘΡΟΠΟΙΟΣ ΜΠΟΥΛΙΟΣ ΧΡ. ΓΙΑΝΝΑΚΗΣ`, AFM `079242023`, and total €399.90 including VAT. Legacy quotations and page attribution need correction against the visual PDF.
- `doc_002` (`data/raw/doc_2_digital.pdf`): invitation for Oinousses–Chios maritime route; €1,656.08 on page 1 is a **per complete trip** rate excluding VAT; €1,059.89 on page 4 is a performance guarantee. PDF text layer visibly has Greek-character corruption. Absence of selected contractor is provisional pending original-PDF review.
- `doc_003` (`data/raw/doc_3_digital.pdf`): award to `ΚΟΝΤΗΣ ΜΟΝΟΠΡΟΣΩΠΗ Ε.Π.Ε.`, AFM `095367575`, total €2,015 including VAT on page 2; page 1 includes €2,200 estimated budget. Legacy contractor evidence incorrectly states page 1.
- `Ψ6ΓΧ7ΛΛ-19Χ_page1.json`: only page-level development annotation; no independent visual verification established here.

The above observations came from supplied extracted-text review material, not an original-PDF visual audit. All remain `pending` until human review.

## Pilot-specific decisions (12 Nov 2026)

- The user confirmed `685Κ465274-Χ1Ψ` page 2 is completely blank in the original PDF. Retain it as a separate blank-page/workflow-behavior case, but **exclude** it from primary field-extraction accuracy/F1.
- The pilot uses **page-level** annotations on 9 nonblank pages. Absence is scoped strictly to the annotated page; no inference from other pages.
- Individual service providers in concluded work/service contracts count as `contractor` under the operational definition above. Record a note about their role; do not treat the issuing body’s tax ID as `contractor_tax_id`.
- All nine records are draft candidate labels transcribed from supplied page images; `review.status=pending`, not human-verified.
- Do not score these pilot development annotations as held-out test results.


## Test-set annotation decisions (v1)

- Contract amendments / extensions decided by a body → `administrative_decision` (not `contract`, not `award_decision`).
- Names are recorded verbatim as written (including patronymic abbreviations, e.g. «ΣΤΡΑΤΑΚΟΣ ΕΥΑ. ΓΕΩΡΓΙΟΣ»).
  If a name appears only in genitive, the value is the nominative and the evidence quotes the genitive.
- Counterparty of a work contract listed as «Συμβαλλόμενος» counts as contractor; scientific leads and signatories do not.
- Issuing authority = the body that takes the decision (e.g. Research Committee), not the administrative unit in the header.

- Approval of a **new** contract / award → `award_decision`; amendment or extension of an existing one → `administrative_decision`.
- When a board (Δ.Σ., Επιτροπή Ερευνών) decides, the board is the issuing authority; the special account / unit in the header is not.
- Contractual role follows the document's formal designation («Συμβαλλόμενος»), even when the object is an allowance; note it.

- Invitations / tenders: contractor and contractor_tax_id are `not_present`; generic words like «αναδόχου» do not name a contractor.
- Generic or collective addressee («ΚΑΘΕ ΕΝΔΙΑΦΕΡΟΜΕΝΟ», «Ως Πίνακας Αποδεκτών») → recipient `uncertain` with note (excluded from scoring).
- Issuing authority = the legal entity acting as «Αναθέτουσα Αρχή» / signing; procurement departments are internal units.
  If the operative text names hospital + unit together as the actor, record both.
- In contracts, the non-authority party is the contractor; the authority's own AFM is a distractor, never contractor_tax_id.

- ΠΡΟΣ: «Πίνακας Αποδεκτών» (στρατιωτικά έγγραφα) → recipient `uncertain`, με τους «Αποδέκτες για Ενέργεια» στα notes. Το ΚΟΙΝ. δεν είναι ποτέ recipient.
- ΠΡΟΣ: «ΚΑΘΕ ΕΝΔΙΑΦΕΡΟΜΕΝΟ» (προσκλήσεις) → γενικός παραλήπτης → `uncertain`.
- Προσκλήσεις και διακηρύξεις → `tender_notice`, contractor και contractor_tax_id `not_present`.
- Συμβάσεις → `contract`. issuing_authority = ο «Αναθέτων»/Αναθέτουσα Αρχή, contractor = ο «Ανάδοχος» βάσει του ορισμού των μερών στην αρχή της σύμβασης, όχι κάθε εμφάνιση της λέξης «ανάδοχος».
- Εντολές αγοράς (π.χ. ΕΑΒ) που αναθέτουν ρητά («ανατίθεται») → `award_decision`.
- Ανάθεση χωρίς κατονομασία αναδόχου → contractor `not_present`, και ας υπάρχει η λέξη «ανάθεση» στο κείμενο.
- ΑΦΜ με πρόθεμα EL → value χωρίς το πρόθεμα (9 ψηφία).
- Προσωπικοί ΑΦΜ υπογραφόντων/εκπροσώπων (π.χ. σε ψηφιακή υπογραφή) = distractor, όχι contractor_tax_id.
- Όταν η απόφαση εκδίδεται «δια» οργάνου (π.χ. Περιφέρεια δια της Περιφερειακής Επιτροπής) → issuing_authority = το όργανο, ο φορέας γράφεται στα notes ως lenient.
- Γνωστό θέμα κειμένου: σε ορισμένα PDF υπάρχουν λατινικοί χαρακτήρες που μοιάζουν με ελληνικούς (π.χ. «ΑΝΑΤIΘETAI», «ETAIΡEIA»). Το evidence αντιγράφεται όπως είναι στο PDF.
- Αποσπάσματα πρακτικών με ενσωματωμένα διαβιβαστικά/εισηγήσεις: τα «ΠΡΟΣ:» των ενσωματωμένων εγγράφων δεν είναι recipient της απόφασης → `not_present`.
- PDF με χαλασμένο text layer (λάθος font encoding): το evidence γράφεται με το σωστό κείμενο όπως φαίνεται στη σελίδα, με `source_kind: "visual"`.

- Συμβάσεις εργασίας/έργου με φυσικό πρόσωπο (π.χ. ΙΔΟΧ, αποφάσεις ΕΛΚΕ): ο «Συμβαλλόμενος»/αντισυμβαλλόμενος = contractor. Ο «Επιστημονικά Υπεύθυνος» είναι distractor.
- Το ίδιο το κείμενο σύμβασης ή η περίληψή της (και παράτασης) → `contract`. Απόφαση που εγκρίνει τροποποίηση/παράταση σύμβασης → `administrative_decision`.
- Τυποποιημένες προκηρύξεις TED/eForms → `tender_notice`. issuing_authority = ο «Αγοραστής» (Επίσημη ονομασία). Η ΕΑΑΔΗΣΥ και το Publications Office είναι distractors.

- ΑΦΜ αναδόχου χωρίς όνομα → contractor_tax_id `present`, contractor `not_present`.
- Χειρόγραφες σημειώσεις πάνω σε σκαναρισμένα έγγραφα δεν αλλάζουν τον τύπο ούτε τα πεδία.
- 9ψήφιοι κωδικοί υλικών/ΑΔΑΜ/ΚΑΕ = distractors για contractor_tax_id, ακόμα κι αν περνούν τον έλεγχο Mod-11.

- Μονομελές όργανο που αποφασίζει (Αντιπεριφερειάρχης, Διευθυντής, Προϊσταμένη) → issuing_authority = το όργανο όπως γράφεται («Ο ΔΙΕΥΘΥΝΤΗΣ Δ.Α. ΚΥΚΛΑΔΩΝ»), η υπηρεσία στα notes ως lenient.
- Ονόματα σε πλάγια πτώση (π.χ. αιτιατική) κρατιούνται αυτούσια· η ονομαστική στα notes ως lenient.
- Αν ο Επιστημονικά Υπεύθυνος είναι και Συμβαλλόμενος, είναι contractor.

- Πρόσκληση προς συγκεκριμένο φορέα, όταν το ίδιο το έγγραφο αναφέρει ότι η ανάθεση σε αυτόν έχει ήδη εγκριθεί → contractor `present` (εξαίρεση στον κανόνα προσκλήσεων).
- ΑΦΜ που αποτυγχάνει στο Mod-11 καταγράφεται όπως γράφεται στο έγγραφο, με σημείωση. Το ground truth αποτυπώνει το έγγραφο, όχι την «ορθή» τιμή.

- «ΠΡΟΣ» μέσα σε συνημμένα υποδείγματα (π.χ. υπεύθυνη δήλωση) δεν είναι recipient του εγγράφου.
- Σε αποφάσεις με ενσωματωμένο πρακτικό επιτροπής: issuing_authority = το όργανο που αποφασίζει, όχι η επιτροπή του πρακτικού. Contractor = ο φορέας στον οποίο γίνεται τελικά η ανάθεση, όχι οι υπόλοιποι αποδεκτοί προσφέροντες.

- Οι ετικέτες ρόλων μέσα στη σύμβαση («ΕΠΙΧΕΙΡΗΜΑΤΙΑΣ», «ΕΤΑΙΡΕΙΑ») δεν καθορίζουν μόνες τους τον ρόλο: issuing_authority = ο δημόσιος φορέας που αναρτά/συμβάλλεται, contractor = ο αντισυμβαλλόμενος.
- Ψηφία που δεν διαβάζονται (σφραγίδα, υπογραφή) → `uncertain`, ακόμα κι αν το Mod-11 επιτρέπει ανακατασκευή· η ανακατασκευή γράφεται μόνο στα notes.

dev annotations:

- Πολλαπλοί ανάδοχοι στο ίδιο έγγραφο (π.χ. κατακύρωση σε ομάδες, πολλές αποφάσεις σε ένα PDF) → contractor και contractor_tax_id `uncertain`, όλοι στα notes. Περιορισμός σχήματος (ένας ανάδοχος ανά έγγραφο).
- Πρόσκληση προς συγκεκριμένο φορέα χωρίς εγκεκριμένη ανάθεση (π.χ. διαπραγμάτευση με μοναδικό προμηθευτή) → recipient `present`, contractor `not_present`.
- Πολλαπλοί παραλήπτες στο «ΠΡΟΣ» → recipient `uncertain`, όλοι στα notes (όπως και οι πολλαπλοί ανάδοχοι).
- Απόφαση Ανάληψης Υποχρέωσης (δέσμευση πίστωσης) → `administrative_decision`, ακόμα κι αν ο τίτλος στη Διαύγεια λέει «ανάθεση».
- ΑΦΜ με λάθος πλήθος ψηφίων (π.χ. 8) καταγράφεται όπως γράφεται· δεν «διορθώνεται» (π.χ. με μηδενικό μπροστά).