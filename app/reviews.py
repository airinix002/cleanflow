"""Clearly labelled fictional feedback for the CleanFlow portfolio."""

from dataclasses import dataclass
from html import escape


@dataclass(frozen=True)
class Review:
    day: str
    service_id: int
    rating: int
    author_uk: str
    author_en: str
    title_uk: str
    title_en: str
    text_uk: str
    text_en: str


REVIEWS = (
    Review("2026-11-24", 1, 5, "Марія", "Mariia", "Регулярний догляд без зайвих пояснень", "Regular cleaning with a clear routine", "Почали з короткого огляду, уточнили, де накопичується пил. Особливо помітно було на полицях і підлозі біля входу.", "They started with a quick walk-through and asked where dust collects. I noticed the biggest difference on the shelves and the hallway floor."),
    Review("2026-11-20", 4, 5, "Андрій", "Andrii", "Вікна після дощу", "Windows after the rain", "Попросив окремо пройтися по рамах і підвіконнях. Після прибирання на склі не залишилося слідів, а на підвіконнях — пилу.", "I asked them to pay attention to the frames and sills. The glass was clear afterwards and the sills were dust-free."),
    Review("2026-11-15", 2, 4, "Олена", "Olena", "Кухня після сезонного прибирання", "A kitchen after a seasonal clean", "Робочі поверхні та зона біля плити стали чистими. Духовку варто було додати під час оформлення: я спочатку вирішила, що вона входить у послугу.", "The worktops and the area around the stove were clean. I should have selected oven cleaning when ordering; I first assumed it was included."),
    Review("2026-11-09", 3, 5, "Дмитро", "Dmytro", "Прибрали після ремонту", "Clean-up after renovation", "Після ремонту найбільше пилу залишилося біля плінтусів і дверей. Команда пройшлася цими зонами, а наприкінці ми разом перевірили підлогу.", "Most of the renovation dust was around the skirting boards and doors. The team covered those areas, and we checked the floors together at the end."),
    Review("2026-10-30", 1, 4, "Софія", "Sofiia", "Зручно для квартири з котом", "Practical for a home with a cat", "Домовилися, куди не заходити, поки кіт у кімнаті. Для наступного візиту зазначу місце для інвентарю в примітках, щоб було простіше почати.", "We agreed which room to skip while the cat was there. Next time I will note where to place equipment so they can get started more quickly."),
    Review("2026-10-23", 2, 5, "Ірина", "Iryna", "Звернули увагу на деталі", "Attention to the details", "На початку показала вапняний наліт біля змішувача й попросила спершу прибрати ванну. У фіналі команда показала, що вдалося очистити.", "At the start I pointed out limescale near the tap and asked them to clean the bathroom first. At the end the team showed me what they had managed to remove."),
    Review("2026-10-14", 4, 4, "Максим", "Maksym", "Спочатку узгодили доступ", "Agreed on access before starting", "У нас є вікно зі складним доступом зовні. Майстри пояснили, що можна вимити безпечно, і перед початком ми уточнили обсяг.", "One window is difficult to reach from outside. The team explained what they could safely clean and we confirmed the scope before they started."),
    Review("2026-10-05", 3, 5, "Наталія", "Nataliia", "Можна розпаковувати речі", "Ready to unpack", "Через дрібний пил від ремонту відкладали переїзд. Особливо допомогло, що підвіконня і доступні полиці протерли до фінального миття підлоги.", "Fine renovation dust had delayed the move. It helped that the team wiped the sills and accessible shelves before the final floor pass."),
)


def localized(tag: str, uk: str, en: str, css: str = "") -> str:
    attributes = f' class="{css}"' if css else ""
    return f'<{tag}{attributes} data-en="{escape(en)}">{escape(uk)}</{tag}>'


def option(value: str, uk: str, en: str, selected: str) -> str:
    active = " selected" if value == selected else ""
    return f'<option value="{escape(value)}" data-en="{escape(en)}"{active}>{escape(uk)}</option>'


def card(review: Review, service: dict) -> str:
    link = f'<a href="/services/{service["id"]}" data-en="{escape(service["name_en"])}">{escape(service["name_uk"])}</a>'
    return f"""<article class="reviewCard">
        <div class="reviewCardMeta">{link}
          <span class="reviewCardStars" aria-hidden="true">{"★" * review.rating}{"☆" * (5 - review.rating)}</span>
          {localized("span", f"{review.rating} із 5", f"{review.rating} out of 5", "cleanSrOnly")}
        </div>
        {localized("h3", review.title_uk, review.title_en)}
        {localized("blockquote", review.text_uk, review.text_en)}
        <footer>
          {localized("span", review.author_uk, review.author_en)}
          <time datetime="{review.day}">{review.day[8:10]}.{review.day[5:7]}.{review.day[:4]}</time>
        </footer>
    </article>"""


def review_page_values(query, services: list[dict]) -> dict[str, str]:
    by_id = {str(service["id"]): service for service in services}
    service_filter = query.get("service", "")
    service_filter = service_filter if service_filter in by_id else ""
    rating_filter = query.get("rating", "")
    rating_filter = rating_filter if rating_filter in {"1","2","3","4","5"} else ""
    sorting = query.get("sort", "latest")
    sorting = sorting if sorting in {"latest","highest","lowest"} else "latest"

    visible = [
        item for item in REVIEWS
        if str(item.service_id) in by_id
        and (not service_filter or str(item.service_id) == service_filter)
        and (not rating_filter or str(item.rating) == rating_filter)
    ]
    visible.sort(key=lambda item: item.day, reverse=True)
    if sorting != "latest":
        visible.sort(key=lambda item: item.rating, reverse=sorting == "highest")

    count = len(visible)
    average = f"{sum(item.rating for item in visible) / count:.1f}" if count else "—"
    distribution = []
    for rating in range(5, 0, -1):
        frequency = sum(item.rating == rating for item in visible)
        width = round(frequency / count * 100) if count else 0
        distribution.append(f"""<li>
          <span>{rating}<span aria-hidden="true"> ★</span></span>
          <span class="ratingTrack" aria-hidden="true"><i style="width:{width}%"></i></span>
          <span>{frequency}</span>
        </li>""")

    sort_options = [
        ("latest", "Спочатку нові", "Newest first"),
        ("highest", "Найвища оцінка", "Highest rated"),
        ("lowest", "Найнижча оцінка", "Lowest rated"),
    ]
    return {
        "average_uk": average.replace(".", ","),
        "average_en": average,
        "count": str(count),
        "distribution": "".join(distribution),
        "service_options": option("", "Усі послуги", "All services", service_filter)
            + "".join(option(key, item["name_uk"], item["name_en"], service_filter) for key, item in by_id.items()),
        "rating_options": option("", "Усі оцінки", "All ratings", rating_filter)
            + "".join(option(str(value), f"{value} із 5", f"{value} out of 5", rating_filter) for value in range(5,0,-1)),
        "sort_options": "".join(option(value, uk, en, sorting) for value, uk, en in sort_options),
        "cards": "".join(card(item, by_id[str(item.service_id)]) for item in visible) or (
            '<div class="reviewEmpty"><p data-en="No example reviews match these filters.">'
            'Демонстраційних відгуків за цими фільтрами немає.</p>'
            '<a href="/reviews" class="pageSecondary pageAction" data-en="Show all reviews">Показати всі відгуки</a></div>'
        ),
    }
