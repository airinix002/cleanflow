"""Editorial details for the seeded service catalog."""

SERVICES = {
    1: {
        "intro": (
            "Для регулярного догляду за квартирою або офісом, коли потрібно прибрати щоденний пил і сліди користування.",
            "For regular care at home or in the office, when everyday dust and marks need attention.",
        ),
        "scope": (
            ("Пил на доступних поверхнях і меблях", "Dusting accessible surfaces and furniture"),
            ("Пилосос і вологе прибирання підлоги", "Vacuuming and damp-mopping floors"),
            ("Догляд за робочими поверхнями кухні й санвузлом", "Cleaning kitchen worktops and the bathroom"),
        ),
        "prepare": ("Звільніть підлогу й поверхні від особистих речей. Вкажіть зони, яким потрібна особлива увага.",
                    "Clear belongings from floors and surfaces. Note any areas that need special attention."),
    },
    2: {
        "intro": (
            "Для першого візиту, сезонного прибирання або простору, який довго не прибирали.",
            "For a first visit, seasonal cleaning or a space that has not been cleaned for some time.",
        ),
        "scope": (
            ("Прибирання підлоги, меблів і доступних плінтусів", "Cleaning floors, furnishings and accessible skirting boards"),
            ("Ретельніший догляд за кухнею та ванною", "More detailed care in the kitchen and bathroom"),
            ("Увага до дверних ручок, вимикачів та інших контактних поверхонь", "Attention to handles, switches and other frequently touched surfaces"),
        ),
        "prepare": ("Якщо потрібна духовка, холодильник або вікна, додайте ці опції в калькуляторі.",
                    "If you need an oven, fridge or windows cleaned, select those extras in the calculator."),
    },
    3: {
        "intro": (
            "Фінальне прибирання після завершення ремонтних робіт, щоб прибрати пил з поверхонь і повернути простір до користування.",
            "A final clean after renovation work is complete, to remove dust from surfaces and make the space usable again.",
        ),
        "scope": (
            ("Зняття ремонтного пилу з доступних поверхонь", "Removing renovation dust from accessible surfaces"),
            ("Пилосос і вологе прибирання підлоги", "Vacuuming and damp-mopping floors"),
            ("Догляд за підвіконнями, дверима та плінтусами", "Care for windowsills, doors and skirting boards"),
        ),
        "prepare": ("Перед візитом завершіть ремонт і приберіть будівельне сміття. Залишки фарби або клею опишіть у заявці.",
                    "Finish the work and remove construction debris before the visit. Describe any paint or adhesive residue in the request."),
    },
    4: {
        "intro": (
            "Окрема послуга для миття доступних вікон. Калькулятор враховує кількість вікон, а не площу кімнати.",
            "A standalone service for accessible windows. The calculator uses window count instead of room area.",
        ),
        "scope": (
            ("Миття доступних поверхонь скла", "Washing accessible glass surfaces"),
            ("Очищення рам і підвіконь", "Wiping frames and windowsills"),
            ("Сушіння скла після миття", "Drying and finishing the glass"),
        ),
        "prepare": ("Звільніть підвіконня. Якщо вікно панорамне або доступ до зовнішнього боку обмежений, зазначте це в примітках.",
                    "Clear the windowsills. Note panoramic glazing or limited access to the outer side in the request."),
    },
}

DEFAULT_SERVICE = {
    "intro": ("Вкажіть обсяг робіт та побажання, щоб отримати орієнтовну ціну.",
              "Enter the scope and your preferences for an estimated price."),
    "scope": (("Уточніть потрібні зони в примітках до замовлення.", "Specify which areas need attention in the order notes."),),
    "prepare": ("Забезпечте доступ до зон, які потрібно прибрати.", "Provide access to the areas you need cleaned."),
}
