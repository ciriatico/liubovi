"""News sites to start from. All of them publish feeds for anyone to read."""

from liubovi.domain.language import Language
from liubovi.domain.news import Source

SUGGESTED_SOURCES = {
    Language.RUSSIAN: [
        Source("Meduza", "https://meduza.io/rss/all"),
        Source("BBC News Русская служба", "https://feeds.bbci.co.uk/russian/rss.xml"),
        Source("DW на русском", "https://rss.dw.com/xml/rss-ru-all"),
        Source("Коммерсантъ", "https://www.kommersant.ru/RSS/news.xml"),
    ],
    Language.POLISH: [
        Source("RMF24", "https://www.rmf24.pl/feed"),
        Source("Gazeta.pl", "https://wiadomosci.gazeta.pl/pub/rss/wiadomosci.xml"),
        Source("Polsat News", "https://www.polsatnews.pl/rss/wszystkie.xml"),
        Source("DW po polsku", "https://rss.dw.com/xml/rss-pol-all"),
    ],
    Language.FRENCH: [
        Source("franceinfo", "https://www.francetvinfo.fr/titres.rss"),
        Source("RFI", "https://www.rfi.fr/fr/rss"),
        Source("France 24", "https://www.france24.com/fr/rss"),
    ],
    Language.ITALIAN: [
        Source("Il Post: Italia", "https://www.ilpost.it/italia/feed/"),
        Source("Il Post: Mondo", "https://www.ilpost.it/mondo/feed/"),
        Source("ANSA", "https://www.ansa.it/sito/ansait_rss.xml"),
        Source("RaiNews", "https://www.rainews.it/rss/tutti"),
    ],
    Language.SPANISH: [
        Source("El País", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada"),
        Source("BBC News Mundo", "https://feeds.bbci.co.uk/mundo/rss.xml"),
        Source("DW Español", "https://rss.dw.com/xml/rss-sp-all"),
        Source("elDiario.es", "https://www.eldiario.es/rss/"),
    ],
    Language.ENGLISH: [
        Source("BBC News", "https://feeds.bbci.co.uk/news/rss.xml"),
        Source("NPR", "https://feeds.npr.org/1001/rss.xml"),
        Source("DW", "https://rss.dw.com/xml/rss-en-all"),
    ],
    Language.PORTUGUESE: [
        Source("g1", "https://g1.globo.com/rss/g1/"),
        Source("BBC News Brasil", "https://feeds.bbci.co.uk/portuguese/rss.xml"),
        Source("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml"),
    ],
}
