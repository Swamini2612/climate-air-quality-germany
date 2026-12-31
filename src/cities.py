from dataclasses import dataclass


@dataclass(frozen=True)
class City:
    city_id: int
    city_name: str
    state_name: str
    latitude: float
    longitude: float


CITIES = (
    City(1, "Berlin", "Berlin", 52.52000, 13.40500),
    City(2, "Hamburg", "Hamburg", 53.55073, 9.99302),
    City(3, "Munich", "Bavaria", 48.13743, 11.57549),
    City(4, "Düsseldorf", "North Rhine-Westphalia", 51.22770, 6.77346),
    City(5, "Stuttgart", "Baden-Württemberg", 48.77580, 9.18290),
    City(6, "Dresden", "Saxony", 51.05040, 13.73730),
    City(7, "Hannover", "Lower Saxony", 52.37590, 9.73200),
    City(8, "Mainz", "Rhineland-Palatinate", 49.99290, 8.24730),
    City(9, "Wiesbaden", "Hesse", 50.08258, 8.24932),
    City(10, "Saarbrücken", "Saarland", 49.23436, 6.99638),
    City(11, "Kiel", "Schleswig-Holstein", 54.32330, 10.12280),
    City(12, "Schwerin", "Mecklenburg-Vorpommern", 53.62937, 11.41316),
    City(13, "Potsdam", "Brandenburg", 52.40093, 13.05914),
    City(14, "Magdeburg", "Saxony-Anhalt", 52.12053, 11.62762),
    City(15, "Erfurt", "Thuringia", 50.98480, 11.02988),
    City(16, "Bremen", "Bremen", 53.07930, 8.80170),
)

