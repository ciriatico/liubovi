from liubovi.domain.language import Language, Level
from liubovi.domain.reading import Difficulty, difficulty, distance
from liubovi.infrastructure.vocabulary import FrequencyLists, base_form

EASY = """
Ieri sono andato al mare con mia sorella. Il tempo era bello e faceva caldo. Abbiamo mangiato
un gelato e parlato di tutto. Poi siamo tornati a casa in treno. Mia madre ha fatto la pasta.
Dopo cena abbiamo visto un film. Era un film molto bello. Oggi piove e resto a casa. Leggo un
libro e bevo un caffè. Domani vado a lavorare. Non ho molta voglia, ma va bene così.
"""
HARD = """
Il provvedimento, impugnato dalle associazioni di categoria dinanzi al tribunale amministrativo
regionale, subordina l'erogazione dei sussidi alla sottoscrizione di una fideiussione, onere
giudicato sproporzionato dai ricorrenti, i quali paventano la paralisi degli appalti già
aggiudicati e l'insolvenza delle cooperative meno capitalizzate, mentre il dicastero ribadisce
la necessità di arginare le frodi emerse durante l'istruttoria, rinviando a un successivo
decreto attuativo la determinazione delle aliquote e delle penali previste per gli inadempienti.
"""


async def test_plain_stories_are_easier_than_legal_prose():
    ranks = await FrequencyLists().ranks(Language.ITALIAN)
    assert ranks["vado"] == ranks["andare"] < 100 < ranks["libro"] < ranks["appalti"]
    texts = [" ".join(t.split()) for t in (EASY, HARD)]
    assert [difficulty([t], Language.ITALIAN, ranks) for t in texts] == ["easy", "hard"]
    assert difficulty(["Troppo corto per dirlo."], Language.ITALIAN, ranks) is None


async def test_the_base_word_of_a_form():
    assert await base_form("чувствительными", Language.RUSSIAN) == "чувствительный"
    assert await base_form("brzdęk-brzdęk", Language.POLISH) == "brzdęk-brzdęk"


def test_the_texts_that_suit_a_level():
    found = ["hard", None, "medium", "easy"]
    order = sorted(found, key=lambda d: distance(d and Difficulty(d), Level.A2))
    assert order == ["easy", "medium", None, "hard"]
