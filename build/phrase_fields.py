"""
Раскладка полей статьи фразеологического словаря из базы Лугъата по языкам.

В базе поля crimean_tatar / russian перепутаны непоследовательно: у части статей РУ→КТ они перевёрнуты, у части
нет; в трёхъязычной части словаря в одном поле стоит «КТ / РУ», в другом — украинский перевод (5435:
crimean_tatar = «хліб насущний», russian = «алланынъ (берген) нимети / хлеб насущный»). Поэтому направление статьи
(entry_lang) не годится — язык определяется у каждого куска (поле, разрезанное по « / ») отдельно (langdet).

    split_fields(crimean_tatar, russian, entry_lang) -> {"kt", "ru", "uk", "note", "fix"}

note — непустая, если запись неполная (нет КТ или русской части) и её надо проверить глазами;
fix — что поправлено механически (дописана пропущенная открывающая скобка), проверки не требует.
"""
import re

from langdet import scores

# закрывающая скобка без открывающей: «(бир шей) ёлуна тюшмек» записано как «бир шей) ёлуна тюшмек» — так и в
# исходном словаре (разбор phase0 восстанавливает скобку: leading_paren_restored); нумерация «а) … б) …» — не то
CUT = re.compile(r"^[^(]*\)")
SENSE = re.compile(r"(?:^|(?<=[\s;,.]))(?:[а-я]|\d{1,2})\)")


def _strong(t, o):
    """Явный перевес голосов: не меньше 2 и втрое больше противоположных."""
    return t >= 2 and t >= 3 * o


def split_fields(ct, ru, entry_lang):
    """По умолчанию кусок остаётся там, куда его ставит прежнее правило (у статей РУ→КТ поля перевёрнуты — верно
    для ~95% таких статей и ~99,6% статей КТ→РУ); переносится только при явном перевесе по словам или если он
    украинский. Так русские фразы из «двуязычных» слов («совет да любовь», «умер; околел») не уезжают в КТ."""
    ct, ru = (ct or "").replace("\xad", "").strip(), (ru or "").replace("\xad", "").strip()
    fields = ((ct, "ru"), (ru, "kt")) if entry_lang == "ru" else ((ct, "kt"), (ru, "ru"))
    parts = {"kt": [], "ru": [], "uk": []}
    for field, expected in fields:
        for piece in (p.strip() for p in field.split(" / ")):
            if not piece:
                continue
            vk, vr, uk = scores(piece)
            if uk and uk >= max(vk, vr):
                lg = "uk"
            elif expected == "ru" and _strong(vk, vr):
                lg = "kt"
            elif expected == "kt" and _strong(vr, vk):
                lg = "ru"
            else:
                lg = expected
            parts[lg].append(piece)
    # одно поле пустое, в другом несколько кусков («агъа (я да бейэфенди) / большой барин») — кусок, больше
    # похожий на недостающий язык, переезжает туда
    for empty, full in (("kt", "ru"), ("ru", "kt")):
        if not parts[empty] and len(parts[full]) > 1:
            def lean(p, e=empty):
                vk, vr, _ = scores(p)
                return (vk - vr) if e == "kt" else (vr - vk)
            best = max(parts[full], key=lean)
            parts[full].remove(best)
            parts[empty].append(best)
    notes, fixes = [], []
    for lg in ("kt", "ru"):
        for i, p in enumerate(parts[lg]):
            if CUT.search(SENSE.sub(" ", p)):
                parts[lg][i] = "(" + p
                fixes.append(f"добавлена «(» в начале ({lg})")
    if not parts["kt"]:
        notes.append("нет крымскотатарской части")
    if not parts["ru"]:
        notes.append("нет русской части")
    if len(parts["kt"]) > 1 or len(parts["ru"]) > 1:
        notes.append("несколько кусков одного языка — проверить раскладку")
    return {"kt": " / ".join(parts["kt"]), "ru": " / ".join(parts["ru"]), "uk": " / ".join(parts["uk"]),
            "note": "; ".join(notes), "fix": "; ".join(fixes)}
