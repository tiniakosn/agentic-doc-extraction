"""Shared task definition for all extractors (text and VLM).

One definition guarantees that S1/S2/S3 receive identical instructions;
each extractor adds only one modality-specific sentence. This keeps the
text-vs-vision comparison controlled.
"""

DOCUMENT_TYPES = (
    "award_decision",
    "tender_notice",
    "contract",
    "administrative_decision",
)

DOCUMENT_TYPE_INSTRUCTIONS = (
    "Για το document_type δώσε ως value ΑΚΡΙΒΩΣ μία από τις τιμές: "
    "award_decision (απόφαση που αναθέτει ή κατακυρώνει σε ανάδοχο), "
    "tender_notice (πρόσκληση, διακήρυξη ή προκήρυξη διαγωνισμού), "
    "contract (το κείμενο σύμβασης ή συμφωνητικού ή περίληψή του), "
    "administrative_decision (κάθε άλλη διοικητική απόφαση, π.χ. "
    "τροποποίηση σύμβασης, ανάληψη υποχρέωσης, συγκρότηση επιτροπής). "
    "Αν καμία δεν ταιριάζει με βεβαιότητα, δώσε status uncertain. "
)

EXTRACTION_RULES = (
    "Επέστρεψε αποκλειστικά έγκυρο JSON με τα πεδία "
    "document_type, issuing_authority, recipient, "
    "contractor και contractor_tax_id. "
    "Κάθε πεδίο περιέχει value, status, evidence. "
    "Επιτρεπόμενα status: present, not_present, uncertain. "
    "Για present απαιτούνται value και evidence. "
    "Για not_present δώσε value=null και evidence=null. "
    "Για uncertain μην επινοείς πληροφορίες. "
    + DOCUMENT_TYPE_INSTRUCTIONS
    + "Ο παραλήπτης μιας πρόσκλησης δεν είναι απαραίτητα ανάδοχος. "
    "Μην υποθέτεις ανάθεση χωρίς ρητή τεκμηρίωση. "
    "Μη συμπληρώνεις μη τεκμηριωμένα στοιχεία. "
)

TEXT_MODALITY_NOTE = "Το κείμενο μπορεί να προέρχεται από OCR με λάθη και προβλήματα reading order. "
IMAGE_MODALITY_NOTE = "Το evidence πρέπει να προέρχεται από το ορατό κείμενο της εικόνας. "