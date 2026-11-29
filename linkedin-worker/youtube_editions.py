"""Reviewed Molina Invest editions for the existing evening LinkedIn slot."""
import json
import re
from pathlib import Path

from content import validate_post
from core import LOCAL_TZ, _date
import render_daily

FILE_NAME = 'youtube-editions.json'
SLOT = '18:00'
SUBSCRIBE = 'https://youtube.com/@molinaInvest?sub_confirmation=1'


def load_editions(path):
    path = Path(path)
    if not path.exists():
        return []
    items = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(items, list) or any(not isinstance(e, dict) for e in items):
        raise ValueError('O catálogo do YouTube precisa ser uma lista de pautas.')
    seen_ids, seen_text, seen_titles = set(), set(), set()
    for edition in items:
        key = edition.get('edition_id', '')
        video = edition.get('source_video_id', '')
        if not isinstance(key, str) or not re.fullmatch(r'[a-z0-9-]+', key):
            raise ValueError('ID inválido no catálogo do YouTube.')
        if not isinstance(video, str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}', video):
            raise ValueError('Informe o ID do vídeo público de origem.')
        if edition.get('reviewed') is not True or edition.get('sources') != [
            'https://www.youtube.com/watch?v=' + video
        ]:
            raise ValueError('Cada pauta exige revisão e vídeo de origem.')
        if type(edition.get('body')) is not str or edition['body'].count(SUBSCRIBE) != 1:
            raise ValueError('Inclua o link de inscrição solicitado exatamente uma vez.')
        if (not isinstance(edition.get('visual_lines'), list) or len(edition['visual_lines']) != 3
                or not all(isinstance(p, str) and p.strip() for p in edition['visual_lines'])
                or not isinstance(edition.get('visual_title'), str) or not edition['visual_title'].strip()):
            raise ValueError('Imagem do YouTube precisa de título e três pontos.')
        validate_post(dict(edition, id=key, slot=SLOT, image='media/render-pendente.png'))
        title = edition['title'].casefold()
        if key in seen_ids or edition['body'] in seen_text or title in seen_titles:
            raise ValueError('Pauta duplicada no catálogo do YouTube.')
        seen_ids.add(key)
        seen_text.add(edition['body'])
        seen_titles.add(title)
    return items


def prepare_editions(state, editions, planned, work, store, preflight):
    """Build replacements for reconciled, unjournaled 18:00 posts only.

    Keep the original queue ID/slot/order, and never assign a used edition again,
    even after a daily catalog entry is eventually compacted.
    """
    used = set(state.get('youtube_editions_used', []))
    available = [e for e in editions if e['edition_id'] not in used]
    known = {r['id'] for r in state['journal']}
    catalog = {p['id']: p for p in state['catalog']}
    bodies = {p['body'] for p in state['catalog']}
    replacements, media = {}, {}
    seen_days = set()

    for item in planned:
        if not available:
            break
        post_id = item['id']
        original = catalog[post_id]
        local = _date(item['due_at']).astimezone(LOCAL_TZ)
        if (original['slot'] != SLOT or local.strftime('%H:%M') != SLOT or
                post_id in known or original.get('youtube_edition') or local.date() in seen_days):
            continue
        edition = available.pop(0)
        if edition['body'] in bodies:
            raise ValueError('Texto do YouTube já está no catálogo; não reaproveite uma pauta.')
        # Do not permit editorial data to override the durable identity or schedule.
        fields = ('title', 'body', 'sources', 'visual_title', 'visual_lines',
                  'source_video_id', 'source_reviewed_at', 'reviewed')
        revised = dict(original, **{key: edition[key] for key in fields if key in edition})
        revised['youtube_edition'] = edition['edition_id']
        revised.pop('source_checks', None)
        render_daily.render(revised, root=work)
        url = store.publish_image(work / revised['image'])
        preflight(url)
        replacements[post_id] = revised
        media[post_id] = url
        used.add(edition['edition_id'])
        bodies.add(revised['body'])
        seen_days.add(local.date())

    if replacements:
        state['catalog'] = [replacements.get(p['id'], p) for p in state['catalog']]
        state['media'].update(media)
        state['youtube_editions_used'] = sorted(used)
    return len(available), len(replacements)
