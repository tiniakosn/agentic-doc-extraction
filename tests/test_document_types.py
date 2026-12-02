from src.evaluation.normalization import normalize_document_type as ndt


def test_canonical_and_legacy_labels():
    assert ndt("award_decision") == "award_decision"
    assert ndt("Tender Notice") == "tender_notice"
    assert ndt("invitation") == "tender_notice"
    assert ndt("contract_summary") == "contract"
    assert ndt("commitment_decision") == "administrative_decision"


def test_greek_descriptions():
    assert ndt("Απόφαση Απευθείας Ανάθεσης") == "award_decision"
    assert ndt("Κατακύρωση διαγωνισμού") == "award_decision"
    assert ndt("Πρόσκληση υποβολής προσφοράς") == "tender_notice"
    assert ndt("Περίληψη διακήρυξης") == "tender_notice"
    assert ndt("Ιδιωτικό συμφωνητικό") == "contract"
    assert ndt("Απόφαση Ανάληψης Υποχρέωσης") == "administrative_decision"


def test_amendment_is_not_an_award():
    assert ndt("Τροποποίηση σύμβασης ανάθεσης έργου") == "administrative_decision"


def test_unknown_is_not_forced():
    assert ndt("Βεβαίωση") == "βεβαιωση"