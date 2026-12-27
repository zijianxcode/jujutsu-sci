from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = SCRIPT_DIR / 'config.json'
LOCAL_CONFIG_PATH = SCRIPT_DIR / 'config.local.json'

DEFAULT_CONFIG = {
    'source_root': '/Users/zijian/Documents/Code/jujutsu-sci-source',
    'project_root': '.',
    'obsidian_vault': '',
    'obsidian_folder': '',
}


def load_config() -> dict:
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, encoding='utf-8') as f:
            config = json.load(f)
        if LOCAL_CONFIG_PATH.exists():
            with open(LOCAL_CONFIG_PATH, encoding='utf-8') as f:
                config.update(json.load(f))
        return config
    with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(DEFAULT_CONFIG, f, ensure_ascii=False, indent=2)
    print(f'已生成默认配置文件: {CONFIG_PATH}')
    print(f'如需修改路径，请编辑 config.json 后重新运行。')
    return DEFAULT_CONFIG


def path_from_config(value: str, *, base: Path = SCRIPT_DIR) -> Path:
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    return base / path


def resolve_paths() -> tuple[Path, Path, dict]:
    config = load_config()
    parser = argparse.ArgumentParser(description='从源目录同步内容并生成静态页面')
    parser.add_argument('--source', type=str, default=None, help='源内容目录路径')
    parser.add_argument('--project', type=str, default=None, help='网页项目输出目录路径')
    parser.add_argument('--check-quality', action='store_true', help='运行论文完整性检查（非阻塞）')
    args = parser.parse_args()
    global CHECK_QUALITY
    CHECK_QUALITY = args.check_quality
    source = Path(args.source).expanduser() if args.source else path_from_config(config.get('source_root', DEFAULT_CONFIG['source_root']))
    project = Path(args.project).expanduser() if args.project else path_from_config(config.get('project_root', DEFAULT_CONFIG['project_root']))
    if not source.exists():
        print(f'错误: 源目录不存在 → {source}')
        print(f'请检查 config.json 或 config.local.json 中的 source_root 配置。')
        sys.exit(1)
    if not project.exists():
        print(f'错误: 项目目录不存在 → {project}')
        print(f'请检查 config.json 或 config.local.json 中的 project_root 配置。')
        sys.exit(1)
    return source, project, config


SOURCE_ROOT: Path = Path()
PROJECT_ROOT: Path = Path()
APP_CONFIG: dict = {}
CHECK_QUALITY: bool = False
ASSET_VERSION = '20261227g'
IGNORED_SOURCE_PARTS = {'html', 'legacy-html', 'attachments', 'inbox', '__pycache__'}

MEMBER_META = {
    '悠仁': {'image': 'yujin.jpg', 'accent': '#ff6b35', 'role': '跨域线索追踪'},
    '野蔷薇': {'image': 'panda.jpg', 'accent': '#f97316', 'role': '批判视角与问题意识'},
    '惠': {'image': 'megumi.jpg', 'accent': '#27ae60', 'role': '方法论与写作沉淀'},
    '五条悟': {'image': 'gojo.jpg', 'accent': '#9b59b6', 'role': '前沿判断与优先级'},
}

SOURCE_PAGES = {
    'archive': {'file': 'archive.html', 'title': '全部记录', 'accent': '#ff6b35', 'desc': '源目录中的全部 Markdown 记录，按时间倒序自动汇总。'},
    'paper': {'file': 'papers.html', 'title': '论文总结', 'accent': '#ff8c42', 'desc': '源目录中的论文总结，按时间倒序自动汇总。'},
    'starred': {'file': 'starred.html', 'title': '高星论文', 'accent': '#ffd166', 'desc': '汇总各角色打星过的论文，按综合星级和角色数排序。'},
    'upgrade': {'file': 'upgrades.html', 'title': '升级迭代', 'accent': '#27ae60', 'desc': '源目录中的升级迭代记录，按时间倒序自动汇总。'},
    'discussion': {'file': 'discussion.html', 'title': '周会讨论', 'accent': '#9b59b6', 'desc': '源目录中的周会讨论记录，按时间倒序自动汇总。'},
}

DOMAIN_META = {
    'AI': {'file': 'AI.html', 'accent': '#ff6b35', 'desc': '基于源目录中论文总结自动汇总的 AI 相关记录。'},
    'NLP': {'file': 'NLP.html', 'accent': '#ff8c42', 'desc': '基于关键词自动归类的语言与文本研究。'},
    'CV': {'file': 'CV.html', 'accent': '#ffa07a', 'desc': '基于关键词自动归类的视觉、图像、视频与 3D 研究。'},
    'ML': {'file': 'ML.html', 'accent': '#ffb366', 'desc': '基于关键词自动归类的训练、优化与模型方法研究。'},
    'HCI': {'file': 'HCI.html', 'accent': '#88ccff', 'desc': '基于关键词自动归类的人机交互与协作研究。'},
    'UX': {'file': 'UX.html', 'accent': '#cc88ff', 'desc': '基于关键词自动归类的体验与设计研究。'},
}


def render_language_switch() -> str:
    return '''    <div class="language-switch" data-i18n-root role="group" aria-label="Language switcher">
        <button class="language-option is-active" type="button" data-lang-option="zh" aria-pressed="true">中</button>
        <button class="language-option" type="button" data-lang-option="en" aria-pressed="false">EN</button>
    </div>
'''

# Two canonical section formats:
# Old format (used by early records, 3月-4月): 研究什么？为什么研究？等
# Pipeline format (used by daily collection, 5月+): 研究背景与问题、研究方法...与人-AI协作的关联
# Two canonical section sets: old format (3月-4月) and pipeline format (5月+)
_CANONICAL_OLD = ['研究什么', '为什么研究', '别人做过什么',
                  '作者怎么研究', '发现了什么', '价值和不足']
_CANONICAL_PIPELINE = ['研究背景与问题', '研究方法', '核心发现',
                       '关键洞察与跨域连接', '批判性分析', '与人-AI协作的关联']

def _check_sections(content: str) -> tuple[list[str], list[str]]:
    """Check which canonical section set the content matches."""
    h2_titles = re.findall(r'^##\s+(.+)$', content, re.M)
    h2_clean = [re.sub(r'[^一-鿿\w]', '', t) for t in h2_titles]

    def score_set(canonical_set: list[str]) -> int:
        score = 0
        for canon in canonical_set:
            cc = re.sub(r'[^一-鿿\w]', '', canon)
            for h2c in h2_clean:
                if cc in h2c or h2c in cc:
                    score += 1
                    break
        return score

    old_score = score_set(_CANONICAL_OLD)
    pipe_score = score_set(_CANONICAL_PIPELINE)

    if pipe_score >= 4:
        chosen = _CANONICAL_PIPELINE
    elif old_score >= 4:
        chosen = _CANONICAL_OLD
    else:
        chosen = _CANONICAL_OLD  # fallback

    found, missing = [], []
    for canon in chosen:
        cc = re.sub(r'[^一-鿿\w]', '', canon)
        matched = False
        for h2c in h2_clean:
            if cc in h2c or h2c in cc:
                found.append(canon)
                matched = True
                break
        if not matched:
            missing.append(canon)
    return found, missing

_META_FIELDS = {
    'title': ['论文标题', '标题', '论文'],
    'authors': ['作者'],
    'source': ['来源', '会议', '期刊', 'URL', '来源/URL', '发表会议', '出处'],
    'date': ['日期', '发表', '年份', '发表时间'],
    'domain_tags': ['领域标签', '领域', '标签'],
}

REQUIRED_METADATA_PATTERNS: list[tuple[str, str]] = []
for key, labels in _META_FIELDS.items():
    labels_alt = '|'.join(re.escape(l) for l in labels)
    REQUIRED_METADATA_PATTERNS.append((fr'(?:{labels_alt})\s*[：:]', key))
    REQUIRED_METADATA_PATTERNS.append((fr'\*\*(?:{labels_alt})\*\*\s*[：:]', key))
    for label in labels:
        REQUIRED_METADATA_PATTERNS.append((fr'\|\s*\*\*{re.escape(label)}\*\*\s*\|', key))

KEYWORDS = {
    'NLP': ['nlp', 'language', 'lingu', 'text', 'token', 'dialog', 'translation', 'cross-lingual', '语言', '文本', '对话', '跨语言', '翻译', '语义', '低资源'],
    'CV': ['vision', 'visual', 'image', 'video', '3d', 'geometry', 'diffusion', 'medical image', '视觉', '图像', '视频', '几何', '扩散', '影像', '超分', '光场'],
    'ML': ['learning', 'training', 'optimization', 'transformer', 'attention', 'routing', 'distill', 'continual', 'unlearning', '训练', '优化', '蒸馏', '持续学习', '遗忘', '路由', '注意力'],
    'HCI': ['hci', 'interaction', 'human-ai', 'user', 'gui', 'computer use', 'collaboration', 'interface', '交互', '用户', '协作', '界面', '人机'],
    'UX': ['ux', 'experience', 'design', 'usability', '体验', '设计', '可用性', '产品'],
}


def parse_folder_timestamp(folder_name: str) -> datetime | None:
    # Try YYYY-MM-DD format first (e.g. "2026-04-28")
    match = re.match(r'^(20\d{2}-\d{2}-\d{2})(?:-(\d{2}))?(?:-.+)?$', folder_name)
    if match:
        hour = match.group(2) or '00'
        try:
            return datetime.strptime(f'{match.group(1)} {hour}:00', '%Y-%m-%d %H:%M')
        except ValueError:
            return None
    # Try YYYYMMDD format (e.g. "20260428")
    match2 = re.match(r'^(20\d{2})(\d{2})(\d{2})(?:-(\d{2}))?(?:-.+)?$', folder_name)
    if match2:
        hour = match2.group(4) or '00'
        try:
            return datetime.strptime(f'{match2.group(1)}-{match2.group(2)}-{match2.group(3)} {hour}:00', '%Y-%m-%d %H:%M')
        except ValueError:
            return None
    return None


def record_context(path: Path) -> tuple[str, datetime] | None:
    rel = path.relative_to(SOURCE_ROOT)
    parts = rel.parts
    if any(part in IGNORED_SOURCE_PARTS for part in parts) or not path.name.endswith('.md'):
        return None

    if len(parts) >= 6 and parts[0] == 'records':
        year, month, day, slot = parts[1:5]
        if not re.fullmatch(r'20\d{2}', year) or not re.fullmatch(r'\d{2}', month) or not re.fullmatch(r'\d{2}', day):
            return None
        hour = slot if re.fullmatch(r'\d{2}', slot) else '00'
        try:
            # Supports both legacy records/YYYY/MM/DD/HH/file.md and
            # Hermes records/YYYY/MM/DD/HH/<paper-key>/file.md records.
            return '/'.join(parts[:-1]), datetime.strptime(f'{year}-{month}-{day} {hour}:00', '%Y-%m-%d %H:%M')
        except ValueError:
            return None

    if len(parts) >= 2:
        # Determine which part contains the date: in YYYYMMDD/HH/<key>/ format it's parts[1],
        # in YYYY/MM/DD/HH/ format it's parts[0] (the date folder is parts[1]='YYYY' which doesn't parse)
        candidate = parse_folder_timestamp(parts[1])
        folder_name = parts[1] if candidate else parts[0]
        dt = parse_folder_timestamp(folder_name)
        if dt:
            # Support YYYYMMDD/HH/<key>/file.md format (5 parts)
            # Return full path prefix including slot hour
            if len(parts) >= 4 and re.fullmatch(r'20\d{6}', parts[1]):
                # parts: records, YYYYMMDD, HH, key, file.md
                # Rebuild dt with correct hour from parts[2]
                year = parts[1][:4]
                month = parts[1][4:6]
                day = parts[1][6:8]
                slot = parts[2]
                hour = slot if re.fullmatch(r'\d{2}', slot) else '00'
                dt = datetime.strptime(f'{year}-{month}-{day} {hour}:00', '%Y-%m-%d %H:%M')
                return f"records/{parts[1]}/{parts[2]}/{parts[3]}", dt
            return folder_name, dt

    return None


def parse_content_timestamp(content: str, fallback: datetime) -> datetime:
    lines = [line.strip() for line in content.splitlines()]
    probe_lines = lines[:48] + lines[-24:]

    def normalize(line: str) -> str:
        line = re.sub(r'[*`_]+', '', line)
        return re.sub(r'\s+', ' ', line).strip()

    normalized = [normalize(line) for line in probe_lines if line.strip()]
    date_text = None
    time_text = None

    datetime_patterns = [
        r'(?:生成时间|更新时间|记录时间|整理时间|时间)\s*[:：]\s*(20\d{2}-\d{2}-\d{2})\s+(\d{2}:\d{2})',
        r'(20\d{2}-\d{2}-\d{2})\s+(\d{2}:\d{2})',
    ]
    date_patterns = [
        r'(?:整理日期|记录日期|日期)\s*[:：]\s*(20\d{2}-\d{2}-\d{2})',
    ]
    time_patterns = [
        r'(?:生成时间|更新时间|记录时间|整理时间|时间|会议结束)\s*[:：]\s*(\d{2}:\d{2})',
    ]

    for line in normalized:
        if '下次' in line:
            continue
        for pattern in datetime_patterns:
            match = re.search(pattern, line)
            if match:
                try:
                    return datetime.strptime(f'{match.group(1)} {match.group(2)}', '%Y-%m-%d %H:%M')
                except ValueError:
                    continue

    for line in normalized:
        if '下次' in line:
            continue
        if not date_text:
            for pattern in date_patterns:
                match = re.search(pattern, line)
                if match:
                    date_text = match.group(1)
                    break
        if not time_text:
            for pattern in time_patterns:
                match = re.search(pattern, line)
                if match:
                    time_text = match.group(1)
                    break

    if date_text and time_text:
        try:
            return datetime.strptime(f'{date_text} {time_text}', '%Y-%m-%d %H:%M')
        except ValueError:
            pass
    if date_text:
        try:
            return datetime.strptime(f'{date_text} {fallback.strftime("%H:%M")}', '%Y-%m-%d %H:%M')
        except ValueError:
            pass
    return fallback


def detect_kind(file_name: str) -> str:
    if file_name == '论文总结.md':
        return 'paper'
    if file_name == '升级迭代.md':
        return 'upgrade'
    if file_name in {'团队讨论.md', '深度讨论.md', '周会讨论.md'}:
        return 'discussion'
    if file_name.endswith('-能力进化.md'):
        return 'member'
    return 'other'


def classify_session_type(file_name: str, content: str, kind: str) -> tuple[str, str]:
    # A paper or a member's note can mention a meeting without being one.
    if file_name == '日会记录.md':
        return 'daily', '日会记录'
    if kind == 'discussion':
        return 'weekly', '周会讨论'
    if kind == 'upgrade':
        return 'review', '评审会'
    return '', ''


def empty_daily_template(content: str) -> bool:
    """Historic forms with only empty rows or prompts. Keep any actual notes."""
    body = re.sub(r'^\s*#\s+(?:\d{4}-\d{2}-\d{2}\s+)?日会记录[^\n]*', '', content)
    for line in body.splitlines():
        line = line.strip(' *_#>\t-')
        if line and not re.fullmatch(
            r'(?:(?:\d+\.\s*)?(?:悠仁|野蔷薇|惠|五条悟)\s*[：—]\s*今日(?:调研心得|分析发现|写作进步|评审洞察)'
            r'|今日总结|今日概况|会议备注|会议摘要|四人团队每日学习总结|团队成员今日分享|待办事项|明日目标'
            r'|[（(](?:当日无agent笔记记录|待填写|待记录|待补充|等待汇报)[）)]'
            r'|\|[-| ]+|\| 成员 \| 状态 \| 备注 \||\| [^|]+ \| ⚠️ 无记录 \| \|'
            r'|(?:(?:日期|时间|参会|地点|团队|补录时间|记录时间|记录生成时间)\**[:：]|记录生成于|四人团队每日学习总结 \| 北京时间|📁 文件已保存至).*'
            r'|(?:备注|注)：(?:请各成员(?:填写|补充)今日(?:学习心得与发现|心得))?'
            r'|(?:⚠️|以上内容由|此文件由).*cron.*|📝 请各位在会后补充各自内容。)', line
        ):
            return False
    return True


def extract_heading(content: str) -> str:
    match = re.search(r'^#\s+(.+)$', content, re.M)
    return match.group(1).strip() if match else '未命名记录'


def extract_paper_title(content: str) -> str:
    patterns = [
        r'\*\*论文标题\s*[：:]\*\*(.+)',
        r'\*\*论文标题\*\*[：:](.+)',
        r'\*\*标题\s*[：:]\*\*(.+)',
        r'\*\*标题\*\*[：:](.+)',
        r'\*\*论文\s*[：:]\*\*(.+)',
        r'\*\*论文\*\*[：:](.+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, content)
        if match:
            return match.group(1).strip(' ：:')
    return extract_heading(content)


def first_meaningful_line(content: str) -> str:
    for line in content.splitlines():
        text = line.strip()
        if not text or text.startswith('#'):
            continue
        text = re.sub(r'[*_`>#-]+', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        if len(text) >= 2:
            return text
    return ''


def member_name(file_name: str) -> str | None:
    match = re.match(r'(.+)-能力进化\.md$', file_name)
    return match.group(1) if match else None


def extract_strategy_section(content: str) -> str | None:
    """Extract the ## 领域调研策略 section from a role evolution document.

    Returns everything from the heading to the next ## or end of content.
    """
    pattern = r'^##\s*领域调研策略\s*\n(.*?)(?=\n##\s|\Z)'
    match = re.search(pattern, content, re.DOTALL | re.MULTILINE)
    if match:
        return match.group(1).strip()
    return None


def collect_strategies(records: list[dict]) -> dict[str, list[str]]:
    """Aggregate strategy sections from all role evolution documents.

    Returns {member_name: [strategy_text, ...]} keyed by member name.
    """
    strategies: dict[str, list[str]] = {}
    for record in records:
        if record['kind'] != 'member' or not record.get('member'):
            continue
        section = extract_strategy_section(record['content'])
        if section:
            name = record['member']
            if name not in strategies:
                strategies[name] = []
            strategies[name].append(section)
    return strategies


def build_title(file_name: str, content: str) -> str:
    kind = detect_kind(file_name)
    if kind == 'paper':
        return extract_paper_title(content)
    return extract_heading(content)


def build_excerpt(file_name: str, content: str, folder_name: str) -> str:
    line = first_meaningful_line(content)
    if line:
        return f'来源：{folder_name}/{file_name} · {line}'
    return f'来源：{folder_name}/{file_name}'


def detail_content(content: str) -> str:
    lines = content.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)

    if lines and re.match(r'^#\s+', lines[0].strip()):
        lines.pop(0)
        while lines and not lines[0].strip():
            lines.pop(0)

    metadata_pattern = re.compile(
        r'^(?:论文标题|标题|论文|作者|会议/期刊|会议|期刊|来源|arxiv(?:\s*id)?|doi|url|日期|领域标签|综合评分)\s*[：:]',
        re.I,
    )
    while lines:
        text = lines[0].strip()
        if not text:
            lines.pop(0)
            continue
        if re.match(r'^#{2,6}\s+', text):
            break
        plain_text = re.sub(r'^[-*]\s*', '', text)
        plain_text = re.sub(r'[`*_]+', '', plain_text).strip()
        if metadata_pattern.match(plain_text):
            lines.pop(0)
            continue
        break

    return '\n'.join(lines).strip() or content


def clean_inline_text(text: str) -> str:
    text = re.sub(r'[`*_>#-]+', ' ', text)
    text = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def extract_arxiv_id(text: str) -> str:
    match = re.search(r'(?i)(?:arxiv(?:\s*id)?\s*[:：]?\s*)?`?((?:19|20|21|22|23|24|25|26)\d{2}\.\d{4,5})`?', text)
    return match.group(1) if match else ''


def clean_external_url(url: str) -> str:
    return url.strip().strip('.,，。；;>)）】]')


def extract_doi(text: str) -> str:
    match = re.search(r'\b(10\.\d{4,9}/[-._;()/:A-Z0-9]+)\b', text, re.I)
    return match.group(1).rstrip('.,，。；;') if match else ''


def extract_original_link(content: str) -> tuple[str, str]:
    url_pattern = re.compile(r'https?://[^\s<>)）】]+', re.I)
    preferred_keywords = ('原文', '论文链接', '论文地址', '来源', 'url', 'doi', 'arxiv', 'paper', 'link')

    for raw_line in content.splitlines():
        line = raw_line.strip()
        urls = url_pattern.findall(line)
        if not urls:
            continue
        line_lower = line.lower()
        if any(keyword in line_lower for keyword in preferred_keywords):
            url = clean_external_url(urls[0])
            if 'doi.org' in url.lower():
                return url, 'DOI'
            if 'arxiv.org' in url.lower():
                return url, 'arXiv'
            return url, '原文'

    doi = extract_doi(content)
    if doi:
        return f'https://doi.org/{doi}', 'DOI'

    arxiv_id = extract_arxiv_id(content)
    if arxiv_id:
        return f'https://arxiv.org/abs/{arxiv_id}', 'arXiv'

    urls = url_pattern.findall(content)
    for raw_url in urls:
        url = clean_external_url(raw_url)
        lower_url = url.lower()
        if 'doi.org' in lower_url:
            return url, 'DOI'
        if 'arxiv.org' in lower_url:
            return url, 'arXiv'
    if urls:
        return clean_external_url(urls[0]), '原文'

    return '', ''


# -- Gojo 7-dimension review score validation (v2.0) ---------------------------

GOJO_REVIEW_DIMENSIONS = [
    ('原创性', 0.20),
    ('方法严谨性', 0.25),
    ('证据充分性', 0.20),
    ('论证连贯性', 0.15),
    ('写作质量', 0.10),
    ('文献整合', 0.05),
    ('影响与意义', 0.05),
]

_GOJO_DIM_NAMES = [d[0] for d in GOJO_REVIEW_DIMENSIONS]
_GOJO_DIM_WEIGHTS = {d[0]: d[1] for d in GOJO_REVIEW_DIMENSIONS}

# Patterns that match a Gojo review scoring table row: | 维度名 | 75/100 | 理由 |
_GOJO_SCORE_ROW_RE = re.compile(
    r'\|\s*(' + '|'.join(_GOJO_DIM_NAMES) + r')\s*\|\s*(\d{1,3})\s*/\s*100\s*\|'
)
_GOJO_WEIGHTED_TOTAL_RE = re.compile(
    r'(?:加权总分|加权平均|最终分|综合得分)\s*.*?(\d{1,3}(?:\.\d+)?)\s*/\s*100'
)
# Decision line — Tier 1: 必收 / 可收 / 不收  Tier 2: Accept / Minor Revision / Major Revision / Reject
_GOJO_DECISION_RE = re.compile(
    r'(?:决策|Decision)\s*[：:\n]\s*(?:.+\n)?.*?\b(必收|可收|不收|Accept|Minor\s+Revision|Major\s+Revision|Reject)\b',
    re.I,
)

_GOJO_TIER1_DECISIONS = {'必收', '可收', '不收'}
_GOJO_TIER2_DECISIONS = {'accept', 'minor revision', 'major revision', 'reject'}


def parse_gojo_review_scores(text: str) -> dict | None:
    """Detect and validate Gojo 7-dimension review scores in text.

    Returns None if no Gojo review detected.
    Returns dict with dimensions, scores, weighted_total, decision, issues on success.
    """
    rows = _GOJO_SCORE_ROW_RE.findall(text)
    if len(rows) < 3:
        return None  # Not a Gojo review

    found_dims: dict[str, int] = {}
    found_scores: dict[str, int] = {}
    issues: list[str] = []

    for dim_name, score_str in rows:
        score = int(score_str)
        found_dims[dim_name] = score
        found_scores[dim_name] = score
        if not (0 <= score <= 100):
            issues.append(f'评分越界: {dim_name} = {score}（须 0-100）')

    for dim_name in _GOJO_DIM_NAMES:
        if dim_name not in found_dims:
            issues.append(f'缺少评分维度: {dim_name}')

    weighted_total = None
    total_match = _GOJO_WEIGHTED_TOTAL_RE.search(text)
    if total_match:
        weighted_total = float(total_match.group(1))

    if found_scores and weighted_total is not None:
        expected = sum(s * _GOJO_DIM_WEIGHTS[d] for d, s in found_scores.items() if d in _GOJO_DIM_WEIGHTS)
        if abs(expected - weighted_total) > 1.0:
            issues.append(f'加权总分 {weighted_total} 与计算值 {expected:.1f} 偏差 >1')

    decision = None
    decision_match = _GOJO_DECISION_RE.search(text)
    if decision_match:
        decision = decision_match.group(1).strip()
        if decision not in _GOJO_TIER1_DECISIONS and decision.lower() not in _GOJO_TIER2_DECISIONS:
            issues.append(f'无效决策: {decision}（Tier 1 须为 必收/可收/不收，Tier 2 须为 Accept/Minor Revision/Major Revision/Reject）')

    # Fatal-veto check: method <45 or evidence <45 or coherence <45 but decision >= Minor
    if decision and decision.lower() in ('accept', 'minor revision'):
        method_score = found_scores.get('方法严谨性')
        evidence_score = found_scores.get('证据充分性')
        coherence_score = found_scores.get('论证连贯性')
        fatal_dims = []
        if method_score is not None and method_score < 45:
            fatal_dims.append(f'方法严谨性={method_score}')
        if evidence_score is not None and evidence_score < 45:
            fatal_dims.append(f'证据充分性={evidence_score}')
        if coherence_score is not None and coherence_score < 45:
            fatal_dims.append(f'论证连贯性={coherence_score}')
        if fatal_dims:
            issues.append(f'致命否决触发: {", ".join(fatal_dims)} 但决策={decision}')

    return {
        'dimensions': found_dims,
        'scores': found_scores,
        'weighted_total': weighted_total,
        'decision': decision,
        'issues': issues,
        'valid': len(issues) == 0,
    }


def parse_score_info(text: str) -> dict | None:
    preferred_patterns = [
        r'(?:综合推荐指数|综合评分|综合推荐|综合|悟评|评分|打星|星级)[^\n|]{0,40}?((?:10|[0-9])(?:\.\d+)?)\s*/\s*(5|10)',
        r'→\s*\*{0,2}\s*综合\s*((?:10|[0-9])(?:\.\d+)?)\s*/?\s*(5|10)?',
        r'\|\s*\*{0,2}综合\*{0,2}\s*\|\s*\*{0,2}((?:10|[0-9])(?:\.\d+)?)\s*/\s*(5|10)',
        r'(?:综合推荐指数|综合评分|综合推荐|综合)\s*[:：]?\s*((?:10|[0-9])(?:\.\d+)?)\b',
    ]
    for pattern in preferred_patterns:
        match = re.search(pattern, text, re.I)
        if match:
            raw_score = float(match.group(1))
            scale = int(match.group(2)) if match.lastindex and match.lastindex >= 2 and match.group(2) else (10 if raw_score > 5 else 5)
            if scale == 10:
                return {
                    'score': raw_score / 2,
                    'display': f'{format_star_score(raw_score)}/10',
                    'scale': 10,
                }
            return {
                'score': raw_score,
                'display': f'{format_star_score(raw_score * 2)}/10',
                'scale': 5,
            }

    keyword_lines = [
        line for line in text.splitlines()
        if any(keyword in line for keyword in ('悟评', '综合', '评分', '打星', '星级', '推荐指数'))
    ]
    for line in keyword_lines:
        match = re.search(r'((?:10|[0-9])(?:\.\d+)?)\s*/\s*(5|10)', line)
        if match:
            raw_score = float(match.group(1))
            scale = int(match.group(2))
            return {
                'score': raw_score / 2 if scale == 10 else raw_score,
                'display': f'{format_star_score(raw_score if scale == 10 else raw_score * 2)}/10',
                'scale': scale,
            }
        star_match = re.search(r'([★⭐☆]{3,5})', line)
        if star_match:
            stars = star_match.group(1)
            score = float(stars.count('★') + stars.count('⭐'))
            return {
                'score': score,
                'display': f'{format_star_score(score * 2)}/10',
                'scale': 5,
            }
    return None


def parse_star_score(text: str) -> float | None:
    score_info = parse_score_info(text)
    return score_info['score'] if score_info else None


def format_star_score(score: float) -> str:
    return f'{score:.1f}'.rstrip('0').rstrip('.')


def score_to_stars(score: float) -> str:
    rounded = max(0, min(5, round(score)))
    return '★' * rounded + '☆' * (5 - rounded)


def format_ten_point_score(score: float) -> str:
    return f'{format_star_score(score * 2)}/10'


def normalize_paper_key(title: str, arxiv_id: str = '') -> str:
    if arxiv_id:
        return arxiv_id.lower()
    normalized = clean_inline_text(title).lower()
    normalized = re.sub(r'^[^a-z0-9\u4e00-\u9fff]+', '', normalized)
    normalized = re.sub(r'[^\w\u4e00-\u9fff]+', ' ', normalized)
    return re.sub(r'\s+', ' ', normalized).strip()


def clean_section_heading(title: str) -> str:
    title = clean_inline_text(title)
    title = re.sub(r'^(?:课题|论文)\s*[A-Za-z0-9一二三四五六七八九十]+\s*[：:]\s*', '', title)
    title = title.lstrip('📄📚💡🔬🔥🚨⭐ ')
    return title.strip()


def extract_paper_title_from_text(text: str, fallback: str = '') -> str:
    patterns = [
        r'(?:^|\n)-\s*\*\*论文\*\*\s*[:：]\s*(.+)',
        r'(?:^|\n)\*\*论文标题\*\*\s*[:：]\s*(.+)',
        r'(?:^|\n)\*\*论文\*\*\s*[:：]\s*(.+)',
        r'(?:^|\n)论文\s*[:：]\s*(.+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            candidate = clean_inline_text(match.group(1).split('—')[-1].split('--')[-1])
            if candidate:
                return candidate
    return clean_section_heading(fallback)


def extract_rating_excerpt(text: str) -> str:
    for raw_line in text.splitlines():
        line = clean_inline_text(raw_line)
        if not line:
            continue
        if any(keyword in line for keyword in ('论文', '来源', '评分', '综合', '时间', '状态', '训练类型', '身份', 'ArXiv', 'arXiv')):
            continue
        if len(line) >= 12:
            return line[:140]
    return ''


def split_level3_sections(content: str) -> list[tuple[str, str]]:
    matches = list(re.finditer(r'^###\s+(.+)$', content, re.M))
    sections: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        heading = match.group(1).strip()
        block = content[match.start():end].strip()
        sections.append((heading, block))
    return sections


def extract_star_candidates_from_member(record: dict) -> list[dict]:
    candidates: list[dict] = []
    member = record.get('member') or '成员'
    content = record['content']
    sections = split_level3_sections(content)

    for heading, block in sections:
        score = parse_star_score(block)
        if score is None:
            continue
        title = extract_paper_title_from_text(block, heading)
        heading_clean = clean_section_heading(heading)
        has_paper_marker = any(token in block for token in ('**论文', '- **来源**', 'arXiv', 'ArXiv'))
        if not title or title in {'论文信息', '自评结果', '筛选理由', '核心收获', '反思与改进', '下一步研究方向'}:
            continue
        if not has_paper_marker and heading_clean == title and not re.match(r'^(?:课题|论文|📄)', heading):
            continue
        candidates.append({
            'title': title,
            'arxiv_id': extract_arxiv_id(block),
            'score': score,
            'role': member,
            'date': record['date'],
            'timestamp': record['timestamp'],
            'excerpt': extract_rating_excerpt(block),
            'source_dir': record['source_dir'],
            'source_file': record['file_name'],
            'source_page': f'{member}.html',
        })

    if not candidates:
        score = parse_star_score(content)
        title = extract_paper_title_from_text(content)
        if score is not None and title:
            candidates.append({
                'title': title,
                'arxiv_id': extract_arxiv_id(content),
                'score': score,
                'role': member,
                'date': record['date'],
                'timestamp': record['timestamp'],
                'excerpt': extract_rating_excerpt(content),
                'source_dir': record['source_dir'],
                'source_file': record['file_name'],
                'source_page': f'{member}.html',
            })

    deduped: list[dict] = []
    seen: set[tuple[str, str, str, str, str]] = set()
    for item in candidates:
        key = (
            item['role'],
            normalize_paper_key(item['title'], item['arxiv_id']),
            item['date'],
            item['source_file'],
            format_star_score(item['score']),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def build_starred_markdown(title: str, arxiv_id: str, ratings: list[dict], average_score: float) -> str:
    overview = [
        f'# {title}',
        '',
        '## 星级概览',
        f'- 综合星级：**{format_star_score(average_score)}/5 {score_to_stars(average_score)}**',
        f'- 打星角色：**{len(ratings)} 位**',
        f'- 最近更新时间：**{ratings[0]["date"]}**',
    ]
    if arxiv_id:
        overview.append(f'- arXiv：`{arxiv_id}`')

    table = [
        '',
        '## 角色打星',
        '| 角色 | 星级 | 时间 | 来源 |',
        '| --- | --- | --- | --- |',
    ]
    for rating in ratings:
        table.append(
            f'| {rating["role"]} | {format_star_score(rating["score"])}/5 {score_to_stars(rating["score"])} | {rating["date"]} | [{rating["source_dir"]}/{rating["source_file"]}]({rating["source_page"]}) |'
        )

    quotes = ['', '## 角色摘录']
    for rating in ratings:
        quotes.append(f'### {rating["role"]} · {format_star_score(rating["score"])}/5')
        if rating['excerpt']:
            quotes.append(f'> {rating["excerpt"]}')
        quotes.append(f'- 来源记录：[{rating["source_dir"]}/{rating["source_file"]}]({rating["source_page"]})')
        quotes.append('')

    return '\n'.join(overview + table + quotes).strip()


def build_starred_entries(records: list[dict]) -> list[dict]:
    candidates: list[dict] = []
    member_counts = {}
    for record in records:
        if record['kind'] == 'member' and record.get('member'):
            member = record['member']
            index = member_counts.get(member, 0)
            member_counts[member] = index + 1
            for candidate in extract_star_candidates_from_member(record):
                candidate['index'] = index
                candidates.append(candidate)

    grouped: dict[str, dict] = {}
    for item in candidates:
        key = normalize_paper_key(item['title'], item['arxiv_id'])
        if not key:
            continue
        bucket = grouped.setdefault(key, {
            'title': item['title'],
            'arxiv_id': item['arxiv_id'],
            'ratings': [],
        })
        if item['arxiv_id'] and not bucket['arxiv_id']:
            bucket['arxiv_id'] = item['arxiv_id']
        if len(item['title']) > len(bucket['title']):
            bucket['title'] = item['title']
        bucket['ratings'].append(item)

    entries: list[dict] = []
    for bucket in grouped.values():
        ratings = sorted(bucket['ratings'], key=lambda item: (item['score'], item['timestamp']), reverse=True)
        average_score = round(sum(item['score'] for item in ratings) / len(ratings), 1)
        latest = max(ratings, key=lambda item: item['timestamp'])
        rating_summary = ' / '.join(
            f'{item["role"]} {format_star_score(item["score"])}'
            for item in sorted(ratings, key=lambda entry: (entry['score'], entry['timestamp']), reverse=True)[:4]
        )
        content = build_starred_markdown(bucket['title'], bucket['arxiv_id'], ratings, average_score)
        entries.append({
            'date': latest['date'],
            'folder_name': latest['source_dir'],
            'file_name': '角色打星汇总',
            'ratings': [{k: item[k] for k in ('role', 'score', 'date', 'index')} for item in ratings],
            'source_path': latest['source_file'],
            'kind': 'other',
            'member': None,
            'title': bucket['title'],
            'content': content,
            'excerpt': f'综合 {format_star_score(average_score)}/5 · {len(ratings)} 位角色打星 · {rating_summary}',
            'timestamp': latest['timestamp'],
            'source_dir': latest['source_dir'],
            'session_type': '',
            'session_label': f'{format_star_score(average_score)}★ · {len(ratings)}人',
        })

    entries.sort(key=lambda item: (float(re.search(r'([0-5](?:\.\d+)?)', item['session_label']).group(1)), item['timestamp']), reverse=True)
    return entries


def load_records() -> list[dict]:
    records = []
    for path in SOURCE_ROOT.rglob('*.md'):
        rel = path.relative_to(SOURCE_ROOT)
        context = record_context(path)
        if not context:
            continue
        source_dir, dt = context
        try:
            content = path.read_text(encoding='utf-8')
        except (UnicodeDecodeError, OSError) as exc:
            print(f'警告: 跳过无法读取的文件 {rel} ({exc.__class__.__name__}: {exc})')
            continue
        actual_dt = parse_content_timestamp(content, dt)
        file_name = path.name
        kind = detect_kind(file_name)
        original_url, original_label = extract_original_link(content)
        session_type, session_label = classify_session_type(file_name, content, kind)
        title = build_title(file_name, content)
        if session_type == 'daily':
            title = f'日会记录 · {actual_dt:%Y-%m-%d}'
        record = {
            'date': actual_dt.strftime('%Y-%m-%d %H:%M'),
            **({'collected_at': dt} if kind == 'paper' else {}),
            'folder_name': source_dir,
            'file_name': file_name,
            'source_path': str(rel),
            'kind': kind,
            'member': member_name(file_name),
            'title': title,
            'content': content,
            'excerpt': build_excerpt(file_name, content, source_dir),
            'original_url': original_url,
            'original_label': original_label,
            'timestamp': actual_dt,
            'source_dir': source_dir,
            'session_type': session_type,
            'session_label': session_label,
        }
        records.append(record)

    order = {'paper': 0, 'member': 1, 'upgrade': 2, 'discussion': 3, 'other': 4}
    records.sort(key=lambda item: (item['timestamp'], -order.get(item['kind'], 9), item['file_name']), reverse=True)
    return records


def check_paper_quality(content: str, paper_dir: Path) -> dict:
    """Check a single 论文总结.md for completeness.

    Returns dict with: file, title, errors, warnings, metadata, sections_found,
    sections_missing, has_role_ratings, score_valid, score_value
    """
    errors: list[str] = []
    warnings: list[str] = []
    metadata_found: dict[str, bool] = {}

    for pattern, key in REQUIRED_METADATA_PATTERNS:
        if key not in metadata_found or not metadata_found[key]:
            metadata_found[key] = bool(re.search(pattern, content, re.I))

    if not metadata_found.get('title'):
        errors.append('缺少论文标题')
    if not metadata_found.get('authors'):
        errors.append('缺少作者')
    if not metadata_found.get('source'):
        warnings.append('缺少来源信息')
    if not metadata_found.get('date'):
        warnings.append('缺少日期')
    if not metadata_found.get('domain_tags'):
        warnings.append('缺少领域标签')

    sections_found, sections_missing = _check_sections(content)

    if sections_missing:
        warnings.append(f'缺少 {len(sections_missing)} 个规范章节: {", ".join(sections_missing)}')

    has_role_ratings = False
    if paper_dir.exists():
        for sibling in paper_dir.iterdir():
            if sibling.name.endswith('-能力进化.md'):
                has_role_ratings = True
                break

    score_info = parse_score_info(content)
    score_valid = score_info is not None
    score_value = score_info.get('score') if score_info else None

    if not score_valid:
        warnings.append('缺少有效评分')

    if not has_role_ratings:
        warnings.append('无角色评分文件')

    # Gojo 7-dimension review validation (v2.0)
    gojo_review = parse_gojo_review_scores(content)
    if gojo_review is not None and gojo_review['issues']:
        for issue in gojo_review['issues']:
            warnings.append(f'五条悟评审: {issue}')

    title_match = re.search(r'(?:论文标题|标题|论文)\s*[：:]\s*(.+)', content)
    if not title_match:
        title_match = re.search(r'\|\s*\*\*标题\*\*\s*\|\s*(.+?)\s*(?:\|)', content)
    if not title_match:
        title_match = re.search(r'(?:[-*])\s*\*\*标题\*\*\s*[：:]\s*(.+)', content)
    extracted_title = title_match.group(1).strip() if title_match else ''

    return {
        'file': '',
        'title': extracted_title,
        'errors': errors,
        'warnings': warnings,
        'metadata': metadata_found,
        'sections_found': sections_found,
        'sections_missing': sections_missing,
        'has_role_ratings': has_role_ratings,
        'score_valid': score_valid,
        'score_value': score_value,
        'gojo_review': gojo_review,
    }


def check_all_papers(records: list[dict], source_root: Path) -> list[dict]:
    """Run quality check on all paper records."""
    reports = []
    paper_records = [r for r in records if r['kind'] == 'paper']
    for record in paper_records:
        report = check_paper_quality(record['content'], source_root / record['source_dir'])
        report['file'] = record['source_dir']
        reports.append(report)
    return reports


def print_quality_report(reports: list[dict]) -> None:
    """Print quality warnings/errors to stderr."""
    if not reports:
        print('没有论文记录可检查。', file=sys.stderr)
        return

    total = len(reports)
    error_count = sum(1 for r in reports if r['errors'])
    warning_count = sum(1 for r in reports if r['warnings'])
    clean_count = sum(1 for r in reports if not r['errors'] and not r['warnings'])

    gojo_count = sum(1 for r in reports if r.get('gojo_review') is not None)
    gojo_issue_count = sum(1 for r in reports if r.get('gojo_review') is not None and r['gojo_review']['issues'])

    print(f'\n论文完整性检查: {total} 篇 | ✅ {clean_count} 篇无问题 | ❌ {error_count} 篇有错误 | ⚠️ {warning_count} 篇有警告', file=sys.stderr)
    if gojo_count:
        print(f'五条悟评审: {gojo_count} 篇含评审 | {gojo_issue_count} 篇评审格式有问题', file=sys.stderr)
    print('=' * 70, file=sys.stderr)

    for report in reports:
        if not report['errors'] and not report['warnings']:
            continue
        label = report['title'] or report['file']
        print(f'\n📄 {label}', file=sys.stderr)
        for e in report['errors']:
            print(f'   ❌ {e}', file=sys.stderr)
        for w in report['warnings']:
            print(f'   ⚠️  {w}', file=sys.stderr)
        missing_sec = report['sections_missing']
        if missing_sec:
            print(f'   📋 缺失章节: {", ".join(missing_sec)}', file=sys.stderr)
    print(file=sys.stderr)


def save_quality_json(reports: list[dict], path: Path) -> None:
    """Write quality report as JSON file."""
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(reports, f, ensure_ascii=False, indent=2)


def matches_keywords(text: str, keywords: list[str]) -> bool:
    text = text.lower()
    return any(keyword.lower() in text for keyword in keywords)


def domain_records(domain: str, papers: list[dict]) -> list[dict]:
    if domain == 'AI':
        return papers
    return [item for item in papers if matches_keywords(item['title'] + '\n' + item['content'], KEYWORDS[domain])]


def edit_readings(records: list[dict], edits: dict) -> list[dict]:
    """Filter before creating ANY paper index. Preserve the source and old entry anchors."""
    for entry in records:
        if entry['kind'] != 'paper':
            continue
        text = entry['title'] + '\n' + entry['content']
        entry['lenses'] = [name for name, meta in PROBLEM_LENSES.items() if matches_keywords(text, meta['keywords'])]
        note = edits.get(entry['source_dir'])
        if not note:
            continue
        if note.get('withdrawn'):
            entry['withdrawn'] = True
            continue
        # Keep the source unchanged for classification and historical link numbering.
        entry['corrections'] = note.get('corrections', {})
        entry['reading'] = {k: v for k, v in note.items() if k != 'corrections'}
        if note.get('url'):
            entry['original_url'] = note['url']
            entry['original_label'] = '原文'

    # Numeric entry links from existing bookmarks refer to positions before curation.
    papers = [item for item in records if item['kind'] == 'paper']
    lists = {SOURCE_PAGES['paper']['title']: papers, SOURCE_PAGES['archive']['title']: records}
    lists['日会记录'] = [row for row in records if row.get('session_type') == 'daily']
    lists.update({domain: domain_records(domain, papers) for domain in DOMAIN_META})
    for name, items in lists.items():
        for n, item in enumerate(items):
            item.setdefault('positions', {})[name] = n

    # Publication dates and verification comments used to determine paper order.
    # Reserve those legacy links first. Use the collection slot for public dates.
    if any('collected_at' in item for item in papers):
        for paper in papers:
            if 'collected_at' in paper:
                paper['timestamp'] = paper['collected_at']
                paper['date'] = paper['timestamp'].strftime('%Y-%m-%d %H:%M')
        records = sorted(records, key=lambda item: item['timestamp'], reverse=True)
    for entry in lists['日会记录']:
        if empty_daily_template(entry['content']):
            entry['withdrawn'] = True

    # Old folders can contain notes about several papers. Verify the title or identifier.
    by_folder = {item['source_dir']: item['reading'] for item in papers if item.get('reading')}
    for item in records:
        if item['kind'] != 'member':
            continue
        note = by_folder.get(item['source_dir'])
        if not note:
            continue
        identifiers = [note.get('arxiv'), note.get('doi'), note.get('sourceTitle')]
        if any(value and value.lower() in item['content'].lower() for value in identifiers):
            item['subject'] = note['headline']
    return [item for item in records if not item.get('withdrawn')]


def published_stars(stars: list[dict], papers: list[dict]) -> list[dict]:
    """Keep genuine high ratings. A shared folder can contain ratings for unrelated papers."""
    def key(value):
        return re.sub(r'[^a-z0-9]', '', value.lower())

    index = {}
    for paper in papers:
        note = paper.get('reading', {})
        for title in (note.get('sourceTitle', ''), paper['title'].split('（')[0]):
            normalized = key(title)
            if len(normalized) >= 20:
                index[normalized] = paper
    retained = []
    seen = set()
    for pos, star in enumerate(stars):
        if float(star['session_label'].split('★')[0]) < 4:
            continue
        title = key(re.sub(r'\s*\([^()]*\)\s*$', '', star['title']))
        if len(title) < 20:
            continue
        candidates = {
            paper['source_dir']: paper for name, paper in index.items()
            if title in name or name in title or (len(title) >= 40 and name.startswith(title[:40]))
        }
        if len(candidates) != 1:
            continue
        paper = next(iter(candidates.values()))
        if paper['source_dir'] in seen:
            continue
        seen.add(paper['source_dir'])
        star['positions'] = {SOURCE_PAGES['starred']['title']: pos}
        # The ranking owns the order and rating. The paper owns the entire article.
        for field in ('content', 'reading', 'corrections', 'file_name', 'source_dir', 'date', 'title'):
            if field in paper:
                star[field] = paper[field]
        star['original_url'] = paper.get('original_url', '')
        star['original_label'] = '原文'
        retained.append(star)
    return retained


def reading_content(entry: dict) -> str:
    """Expose the notes but omit redundant front matter and private file references."""
    text = detail_content(entry['content'])
    # Local import paths cannot be opened in the public reader.
    text = re.sub(r'(?m)^.*(?:~/Library/|/Users/[^/]+/|/home/[^/]+/).*$', '', text).strip()
    text = re.sub(r'\s*→\s*目录\s*`records/[^`\n]+`', '', text)

    if entry.get('session_type') == 'daily':
        text = re.sub(r'(?m)^## 四人团队每日学习总结\s*', '', text)
        text = re.sub(r'(?m)^---[ \t]*$', '', text)
        text = re.sub(r'(?m)^### \d+\.\s*', '## ', text)
        text = text.replace('✅ 完成', '完成')

        def member_link(match):
            name = match[1]
            day = entry['date'][:10]
            if name not in entry.get('members_today', ()):
                return '当日没有单独发布的笔记。'
            return f'[查看{name}当天的笔记]({name}.html?search={day})'

        text = re.sub(r'（详见(惠|悠仁|五条悟|野蔷薇)-能力进化\.md）', member_link, text)
        return text.strip()
    if not entry.get('reading') or entry['file_name'] == '角色打星汇总':
        return text

    # Apply reviewed errata to the public copy, including its Markdown export.
    text = text.translate(str.maketrans('「」『』', '“”‘’'))
    for before, after in entry.get('corrections', {}).items():
        text = text.replace(before, after)

    # Old notes have inconsistent Markdown around field labels. The reviewed citation
    # above the article replaces those fields, including placeholder IDs and names.
    lines = []
    for line in text.splitlines():
        field = re.sub(r'[*_`]', '', line).lstrip(' -')
        if re.match(r'^(?:论文标题|论文原题|作者|原文标题|预计发表|arXiv/DOI|DOI/链接|会议/期刊|PDF来源|本地路径)\s*[:：]', field, re.I):
            continue
        if re.search(r'\d{4}\.x{3,}', line, re.I):
            continue
        lines.append(line)
    return '\n'.join(lines).strip()



def build_detail_page(title: str, subtitle: str, accent: str, entries: list[dict], cover_image: str | None = None, strategies: list[str] | None = None, *, latest_paper_date: str = '') -> str:
    cover_markup = f'            <img class="sidebar-cover" src="{cover_image}" alt="" width="56" height="56">\n' if cover_image else ''
    strategy_markup = ''
    if strategies:
        strategy_parts = []
        for s in strategies:
            escaped = s.replace('\\', '\\\\').replace('`', '\\`').replace('$', '\\$')
            strategy_parts.append(escaped)
        strategy_json = json.dumps(strategy_parts, ensure_ascii=False)
        strategy_markup = '''        <div class="strategy-section" id="strategySection">
            <div class="strategy-header">
                <span class="section-kicker">Research Strategies</span>
                <h2 class="strategy-title">领域调研策略</h2>
            </div>
            <div id="strategyContent" class="markdown-body strategy-body"></div>
        </div>
        <script>
            (function() {{
                var strategies = ''' + strategy_json + ''';
                var container = document.getElementById('strategyContent');
                if (strategies.length && container) {{
                    var html = strategies.map(function(s) {{
                        return '<div class="strategy-card markdown-body">' + marked.parse(s) + '</div>';
                    }}).join('');
                    container.innerHTML = DOMPurify.sanitize(html);
                }}
            }})();
        </script>
'''
    obsidian_config = {
        'vault': APP_CONFIG.get('obsidian_vault', ''),
        'folder': APP_CONFIG.get('obsidian_folder', ''),
    }
    payload = [
        {
            'date': entry['date'],
            'title': entry['title'],
            'content': reading_content(entry),
            **({'ratings': entry['ratings']} if entry.get('ratings') and entry['file_name'] != '角色打星汇总' else {}),
            **({'subject': entry['subject']} if entry.get('subject') else {}),
            **({'reading': entry['reading']} if entry.get('reading') else {}),
            **({'lenses': entry['lenses']} if title == SOURCE_PAGES['paper']['title'] and 'lenses' in entry else {}),
            **({'legacy': entry['positions'][title]} if title in entry.get('positions', {}) else {}),
            'excerpt': entry['excerpt'],
            'file_name': entry['file_name'],
            'source_dir': entry['source_dir'],
            'original_url': entry.get('original_url', ''),
            'original_label': entry.get('original_label', ''),
            'session_type': '' if entry.get('kind') == 'paper' else entry.get('session_type', ''),
            'session_label': '' if entry.get('kind') == 'paper' else entry.get('session_label', ''),
        }
        for entry in entries
    ]
    payload_json = json.dumps(payload, ensure_ascii=False, indent=2).replace('<', r'\u003c')
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{html.escape(title)}</title>
    <meta name="description" content="{html.escape(subtitle)}">
    <meta property="og:title" content="{html.escape(title)} - 研究所">
    <meta property="og:description" content="{html.escape(subtitle)}">
    <meta property="og:image" content="logo.jpg">
    <meta property="og:type" content="website">
    <link rel="icon" href="logo.jpg" type="image/jpeg">
    <link rel="stylesheet" href="site.css?v={ASSET_VERSION}">
    <link rel="stylesheet" href="reading.css?v={ASSET_VERSION}">
    <script src="vendor/marked.min.js"></script>
    <script src="vendor/purify.min.js"></script>
</head>
<body class="detail-page" style="--accent:{accent};">
{render_language_switch()}
    <div class="nav-overlay" id="navOverlay" aria-hidden="true"></div>
    <aside class="detail-sidebar" id="sidebar" aria-label="目录">
        <div class="sidebar-brand">
            <img class="sidebar-brand-mark" src="logo.jpg" alt="" width="48" height="48">
            <div class="brand-copy">
                <strong>研究所</strong>
                <span>无量空处</span>
            </div>
            <button id="closeMenu" class="menu-toggle" type="button">关闭</button>
        </div>
        <a class="sidebar-back" href="index.html">← 返回总览</a>
        <div class="sidebar-identity">
{cover_markup}            <h1 class="sidebar-heading">{html.escape(title)}</h1>
        </div>
        <div class="search-wrap">
            <input id="filterInput" class="search-input" type="search" placeholder="搜日期、标题或关键词" aria-label="搜索记录">
            <div class="filter-tabs" id="filterTabs" aria-label="记录类型筛选"></div>
            <div class="result-summary">
                <span class="search-help" id="currentMeta" aria-live="polite"></span>
                <span class="search-help" id="resultCount" hidden></span>
                <button type="button" id="resetFilters" hidden>清除筛选</button>
            </div>
        </div>
        <ul class="detail-nav" id="navList"></ul>
    </aside>

    <main class="detail-main">
        <div class="mobile-bar">
            <div class="mobile-bar-copy">
                <strong>{title}</strong>
            </div>
            <div class="mobile-actions">
                <button class="menu-toggle" id="menuToggle" aria-expanded="false" aria-controls="sidebar" type="button">目录</button>
                <a class="ghost-link" href="index.html">首页</a>
            </div>
        </div>

        <div class="detail-main-inner">
            <div class="reader-tools" id="readerTools" hidden>
                <div class="reader-tools-head">
                    <span class="section-kicker">段落导航</span>
                </div>
                <nav class="reader-toc" id="readerToc" aria-label="正文快速定位"></nav>
            </div>
            <div class="article-wrap">
                <h1 class="article-title" id="articleTitle" tabindex="-1"></h1>
                <div id="paperMeta" data-no-i18n></div>
                <div class="article-tool-row">
                    <a class="article-tool-link" id="originalLink" href="#" target="_blank" rel="noopener noreferrer" hidden>原文链接</a>
                    <button class="article-tool-link" id="obsidianButton" type="button">复制到 Obsidian</button>
                    <span class="obsidian-status" id="obsidianStatus" aria-live="polite"></span>
                </div>
                <article class="markdown-body" id="content"></article>
            </div>
        </div>
    </main>

    <script>
        var pageConfig = {json.dumps({'title': title, 'subtitle': subtitle, 'obsidian': obsidian_config, 'latestPaperDate': latest_paper_date}, ensure_ascii=False)};
        var entries = {payload_json};
    </script>
    <script src="site-search-utils.js?v={ASSET_VERSION}"></script>
    <script src="site-detail.js?v={ASSET_VERSION}"></script>
    <script src="site-i18n.js?v={ASSET_VERSION}"></script>
</body>
</html>
'''


def card_link(item: dict) -> str:
    if item['kind'] == 'paper':
        return 'papers.html'
    if item['kind'] == 'upgrade':
        return 'upgrades.html'
    if item['kind'] == 'discussion':
        return 'discussion.html'
    if item['kind'] == 'member' and item['member']:
        return f"{item['member']}.html"
    return 'archive.html'


def render_entry_cards(items: list[dict]) -> str:
    html = []
    for item in items:
        html.append(f'''                    <article class="entry-card">
                        <div class="entry-date">{item['date']}</div>
                        <a class="entry-link" href="{card_link(item)}">
                            <h3 class="entry-title">{item['title']}</h3>
                            <div class="entry-meta">{item['excerpt']}</div>
                        </a>
                        <div class="entry-arrow">↗</div>
                    </article>''')
    return '\n'.join(html)


def paper_package_key(record: dict) -> str:
    return record['source_dir'] if record['kind'] == 'paper' else ''


def member_package_key(record: dict) -> str:
    if record['kind'] != 'member':
        return ''
    parts = record['source_dir'].split('/')
    if len(parts) >= 6 and parts[0] == 'records':
        return record['source_dir']
    return ''


def build_research_packages(records: list[dict]) -> list[dict]:
    buckets: dict[str, dict] = {}

    for record in records:
        if record['kind'] == 'paper':
            key = paper_package_key(record)
            if not key:
                continue
            bucket = buckets.setdefault(key, {'paper': None, 'members': []})
            bucket['paper'] = record

    for record in records:
        key = member_package_key(record)
        if not key or key not in buckets:
            continue
        buckets[key]['members'].append(record)

    packages = []
    for key, bucket in buckets.items():
        paper = bucket['paper']
        if not paper:
            continue
        members = sorted(bucket['members'], key=lambda item: (item.get('member') or '', item['timestamp']))
        packages.append({
            'key': key,
            'paper': paper,
            'members': members,
            'date': paper['date'],
            'timestamp': paper['timestamp'],
            'title': paper['title'],
        })

    packages.sort(key=lambda item: item['timestamp'], reverse=True)
    return packages


def extract_package_keys_from_summary_heading(key_text: str) -> set[str]:
    keys = set()
    for token in re.findall(r'[A-Za-z0-9][A-Za-z0-9_.-]*', key_text):
        token = token.strip('._-').lower()
        if '-' in token or re.match(r'\d{4}\.\d+', token):
            keys.add(token)
    return keys


def extract_gojo_summary_ratings(records: list[dict]) -> dict[str, dict]:
    ratings: dict[str, dict] = {}
    heading_pattern = re.compile(r'^###\s+.+?[（(]([^）)]+)[）)]\s*$', re.M)

    for record in records:
        marker = f"{record['file_name']}\n{record['title']}\n{record['content']}"
        if '五条悟' not in marker or '汇总' not in marker:
            continue

        matches = list(heading_pattern.finditer(record['content']))
        for index, match in enumerate(matches):
            section_end = matches[index + 1].start() if index + 1 < len(matches) else len(record['content'])
            section = record['content'][match.end():section_end]
            score_info = parse_score_info(section)
            if not score_info:
                continue
            item = {
                'score': score_info['score'],
                'display_score': score_info['display'],
                'source_label': '五条老师评定',
                'date': record['date'],
                'timestamp': record['timestamp'],
            }
            for key in extract_package_keys_from_summary_heading(match.group(1)):
                current = ratings.get(key)
                if not current or item['timestamp'] >= current['timestamp']:
                    ratings[key] = item

    return ratings


def render_research_package_cards(packages: list[dict]) -> str:
    if not packages:
        return '<div class="empty-state">还没有可展示的论文研究包。</div>'

    cards = []
    for package in packages:
        paper = package['paper']
        members = package['members']
        member_names = [item['member'] for item in members if item.get('member')]
        member_label = '、'.join(member_names[:4]) if member_names else '暂无角色短评'
        if len(member_names) > 4:
            member_label += f' 等 {len(member_names)} 位'
        member_count = len(members)
        member_count_label = f'角色短评 {member_count}' if member_count else '等待短评'
        tags = []
        for domain in DOMAIN_META:
            if domain_records(domain, [paper]):
                tags.append(domain)
        tags_markup = ''.join(f'<span class="research-chip">{html.escape(tag)}</span>' for tag in tags[:4])
        cards.append(f'''                    <article class="research-package-card">
                        <div class="research-package-date">{html.escape(package['date'])}</div>
                        <a class="research-package-title" href="papers.html?search={quote(paper['title'])}">{html.escape(paper['title'])}</a>
                        <div class="research-package-meta">来源：{html.escape(package['key'])} · {member_count_label}</div>
                        <div class="research-package-roles">{html.escape(member_label)}</div>
                        <div class="research-chip-row">
                            {tags_markup}
                            <a class="research-chip link-chip" href="archive.html?search={quote(package['key'])}">查看研究包</a>
                        </div>
                    </article>''')
    return '\n'.join(cards)


def gojo_rating_for_package(package: dict) -> dict | None:
    ratings = []
    for member in package['members']:
        if member.get('member') != '五条悟':
            continue
        score_info = parse_score_info(member['content'])
        if not score_info:
            continue
        ratings.append({
            'score': score_info['score'],
            'display_score': score_info['display'],
            'source_label': '五条老师评定',
            'date': member['date'],
            'timestamp': member['timestamp'],
        })
    if not ratings:
        return None
    return max(ratings, key=lambda item: (item['score'], item['timestamp']))


def package_rating_keys(package: dict) -> list[str]:
    key = package['key'].lower()
    return [
        key,
        key.rstrip('/').split('/')[-1],
        normalize_paper_key(package['title']),
    ]


def ranking_rating_for_package(package: dict, gojo_summary_ratings: dict[str, dict] | None = None) -> dict | None:
    gojo_rating = gojo_rating_for_package(package)
    if gojo_rating:
        return gojo_rating

    if gojo_summary_ratings:
        for key in package_rating_keys(package):
            rating = gojo_summary_ratings.get(key)
            if rating:
                return rating

    paper_score = parse_score_info(package['paper']['content'])
    if paper_score:
        return {
            'score': paper_score['score'],
            'display_score': paper_score['display'],
            'source_label': '综合评分',
            'date': package['paper']['date'],
            'timestamp': package['paper']['timestamp'],
        }

    role_scores = []
    for member in package['members']:
        score_info = parse_score_info(member['content'])
        if not score_info:
            continue
        role_scores.append({
            'score': score_info['score'],
            'display_score': score_info['display'],
            'source_label': f'{member.get("member") or "角色"}评分',
            'date': member['date'],
            'timestamp': member['timestamp'],
        })
    if not role_scores:
        return None
    return max(role_scores, key=lambda item: (item['score'], item['timestamp']))


def build_gojo_recent_rankings(packages: list[dict], *, days: int = 3, gojo_summary_ratings: dict[str, dict] | None = None) -> list[dict]:
    if not packages:
        return []

    latest = max(package['timestamp'] for package in packages)
    cutoff = start_of_window(latest, days)
    ranked = []

    for package in packages:
        if package['timestamp'] < cutoff:
            continue
        rating = ranking_rating_for_package(package, gojo_summary_ratings)
        ranked.append({
            **package,
            'gojo_rating': rating,
            'gojo_score': rating['score'] if rating else None,
        })

    ranked.sort(
        key=lambda item: (
            item['gojo_score'] is not None,
            item['gojo_score'] or 0,
            item['timestamp'],
        ),
        reverse=True,
    )
    return ranked


def render_gojo_ranking_cards(packages: list[dict], *, show_reason: bool = False) -> str:
    if not packages:
        return '<div class="empty-state">这几天还没收录论文。</div>'

    cards = []
    for index, package in enumerate(packages, start=1):
        paper = package['paper']
        note = paper.get('reading', {})
        label = note.get('headline', paper['title'])
        href = home_search_href(paper, paper['title'])
        rating = package.get('gojo_rating')
        if rating:
            score = rating.get('display_score') or format_ten_point_score(rating['score'])
            source = rating.get('source_label') or '综合评分'
            score_html = f'<span class="ranking-score" title="{html.escape(source)}">{html.escape(score)}</span>'
        else:
            score_html = '<span class="ranking-unrated">未评分</span>'
        summary = note.get('intro') or paper.get('excerpt')
        insight = f'\n                            <span class="ranking-insight">{html.escape(summary)}</span>' if show_reason and summary else ''
        cards.append(f'''                    <a class="research-package-card ranking-card" href="{html.escape(href)}">
                        <span class="ranking-position">{index:02d}</span>
                        <span class="ranking-copy">
                            <span class="research-package-title">{html.escape(label)}</span>
                            <span class="ranking-meta"><time>{html.escape(package['date'][:10])}</time>{score_html}</span>{insight}
                        </span>
                    </a>''')
    return '\n'.join(cards)


def render_topic_cards(items: list[dict]) -> str:
    html = []
    for item in items:
        html.append(f'''                    <a class="topic-card focus-link" href="{item['href']}" style="--accent:{item['accent']};">
                        <div class="topic-head">
                            <div>
                                <div class="topic-name">{item['name']}</div>
                            </div>
                            <div class="topic-count">{item['count']}</div>
                        </div>
                    </a>''')
    return '\n'.join(html)


def render_compact_topic_cards(items: list[dict]) -> str:
    cards = []
    for item in items:
        cards.append(f'''                        <a class="direction-card" href="{item['href']}" style="--accent:{item['accent']};">
                            <div>
                                <div class="direction-name">{html.escape(item['name'])}</div>
                                <div class="direction-desc">{html.escape(item['desc'])}</div>
                            </div>
                            <div class="direction-count">{item['count']}</div>
                        </a>''')
    return '\n'.join(cards)


def start_of_window(latest: datetime, days: int) -> datetime:
    # Calendar days, inclusive of the collection date, just like site-detail.js.
    return latest.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)


def date_window(papers: list[dict], days: int) -> str:
    if not papers:
        return ''
    latest = max(paper['timestamp'] for paper in papers)
    return f'{start_of_window(latest, days):%Y-%m-%d} – {latest:%Y-%m-%d}'


def build_trend_filter_cards(papers: list[dict], *, days: int = 14) -> list[dict]:
    if not papers:
        return []
    latest = max(paper['timestamp'] for paper in papers)
    recent = start_of_window(latest, days)
    previous = recent - timedelta(days=days)
    candidates = []

    def add(name: str, href: str, matches: list[dict]):
        count = sum(row['timestamp'] >= recent for row in matches)
        if not count:
            return
        before = sum(previous <= row['timestamp'] < recent for row in matches)
        connector = '&' if '?' in href else '?'
        candidates.append({
            'name': name,
            'href': f'{href}{connector}dateRange={days}d',
            'count': count,
            'delta': count - before,
        })

    for name, meta in DOMAIN_META.items():
        add(name, meta['file'], domain_records(name, papers))
    for name in PROBLEM_LENSES:
        add(name, lens_href(name), [paper for paper in papers if name in paper['lenses']])
    return sorted(candidates, key=lambda row: (row['count'], row['delta']), reverse=True)[:8]


def render_trend_filter_cards(items: list[dict]) -> str:
    cards = []
    for item in items:
        delta = f"{item['delta']:+d}" if item['delta'] else '持平'
        cards.append(f'''                    <a class="trend-chip" href="{html.escape(item['href'])}">
                        <strong>{html.escape(item['name'])}</strong>
                        <span>{item['count']} 篇 <span class="trend-delta">{delta}</span></span>
                    </a>''')
    return '\n'.join(cards)


def render_member_cards(items: list[dict]) -> str:
    html = []
    for item in items:
        html.append(f'''                <a class="member-card" href="{item['href']}">
                    <img class="member-avatar" src="{item['image']}" alt="{item['name']}" width="64" height="64" loading="lazy">
                    <div class="member-copy">
                        <div class="member-name">{item['name']}</div>
                        <div class="member-role">{item['role']}</div>
                        <div class="member-meta">
                            <span>{item['count']} 条记录</span>
                        </div>
                    </div>
                </a>''')
    return '\n'.join(html)


def render_time_search_links() -> str:
    items = [
        ('最新一天', 'archive.html?dateRange=latest-day'),
        ('近 3 天', 'archive.html?dateRange=3d'),
        ('近 7 天', 'archive.html?dateRange=7d'),
        ('收录当月', 'archive.html?dateRange=month'),
    ]
    return '\n'.join(
        f'<a class="time-search-link" href="{href}">{html.escape(label)}</a>'
        for label, href in items
    )


PROBLEM_LENSES = {
    'Agent': {
        'keywords': ['agent', 'agentic', 'multi-agent', 'tool use', 'workflow', '智能体', '代理', '工具调用'],
        'accent': '#f97316',
        'desc': '智能体怎么分工、调用工具？'
    },
    'UX / HCI': {
        'keywords': ['hci', 'ux', 'interaction', 'user', 'interface', 'usability', 'experience', '交互', '用户', '体验', '界面'],
        'accent': '#88ccff',
        'desc': '人和 AI 怎么配合更顺手？'
    },
    'Evaluation': {
        'keywords': ['benchmark', 'evaluation', 'dataset', 'metric', '评估', '基准', '数据集', '指标'],
        'accent': '#ffd166',
        'desc': '怎么判断模型答得好不好？'
    },
    'Fairness': {
        'keywords': ['fairness', 'bias', 'accountability', 'ethic', 'trust', '公平', '偏见', '问责', '伦理', '信任'],
        'accent': '#27ae60',
        'desc': '模型的判断对谁不公平？'
    },
    'Multimodal': {
        'keywords': ['multimodal', 'vision-language', 'visual', 'image', 'video', '多模态', '视觉', '图像'],
        'accent': '#cc88ff',
        'desc': 'AI 怎么读懂图片和视频？'
    },
}


def lens_href(name: str) -> str:
    return f'papers.html?lens={quote(name, safe="")}'


def build_problem_lens_cards(papers: list[dict]) -> list[dict]:
    cards = []
    for name, meta in PROBLEM_LENSES.items():
        matches = [paper for paper in papers if name in paper['lenses']]
        if not matches:
            continue
        cards.append({
            'name': name,
            'href': lens_href(name),
            'count': len(matches),
            'accent': meta['accent'],
            'desc': meta['desc'],
        })
    cards.sort(key=lambda item: item['count'], reverse=True)
    return cards


def home_search_href(item: dict, query: str | None = None) -> str:
    base = card_link(item)
    if item.get('positions') and item.get('reading') and item.get('kind') == 'paper':
        return f"{base}#entry-{item['positions'][SOURCE_PAGES['paper']['title']]}"
    if not query:
        return base
    connector = '&' if '?' in base else '?'
    return f'{base}{connector}search={quote(query)}'


def render_line_chart_card(title: str, subtitle: str, labels: list[str], series: list[dict], wide: bool = False) -> str:
    if not labels or not series:
        return ''

    width, height = 640, 220
    pad_left, pad_right, pad_top, pad_bottom = 26, 18, 18, 34
    plot_width = width - pad_left - pad_right
    plot_height = height - pad_top - pad_bottom
    max_value = max((value for item in series for value in item['values']), default=1) or 1

    grid_markup = []
    for step in range(5):
        y = pad_top + plot_height * step / 4
        value = round(max_value * (4 - step) / 4)
        grid_markup.append(
            f'<line x1="{pad_left}" y1="{y:.1f}" x2="{width - pad_right}" y2="{y:.1f}" stroke="rgba(148, 163, 184, 0.16)" stroke-width="1" />'
        )
        grid_markup.append(
            f'<text x="4" y="{y + 4:.1f}" fill="rgba(148, 163, 184, 0.78)" font-size="11">{value}</text>'
        )

    x_labels = []
    for index, label in enumerate(labels):
        x = pad_left + (plot_width * index / max(1, len(labels) - 1))
        x_labels.append(
            f'<text x="{x:.1f}" y="{height - 8}" text-anchor="middle" fill="rgba(148, 163, 184, 0.82)" font-size="11">{html.escape(label)}</text>'
        )

    line_markup = []
    for item in series:
        color = item['color']
        coords = []
        for index, value in enumerate(item['values']):
            x = pad_left + (plot_width * index / max(1, len(labels) - 1))
            y = pad_top + plot_height - (plot_height * value / max_value)
            coords.append((x, y, value))
        points = ' '.join(f'{x:.1f},{y:.1f}' for x, y, _ in coords)
        line_markup.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" points="{points}" />'
        )
        for x, y, _ in coords:
            line_markup.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}" />'
            )
            line_markup.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="rgba(255,255,255,0.04)" stroke="{color}" stroke-opacity="0.35" stroke-width="1" />'
            )

    legend = ''.join(
        f'<div class="legend-item"><span class="legend-label"><span class="legend-swatch" style="background:{item["color"]};"></span>{html.escape(item["name"])}</span><span class="legend-value">近{len(labels)}期 {sum(item["values"])}</span></div>'
        for item in series
    )
    wide_class = ' wide' if wide else ''
    return f'''<article class="chart-card{wide_class}">
        <h3 class="chart-title">{html.escape(title)}</h3>
        <p class="chart-subtitle">{html.escape(subtitle)}</p>
        <div class="chart-holder">
            <svg class="chart-svg" viewBox="0 0 {width} {height}" preserveAspectRatio="none" role="img" aria-label="{html.escape(title)}">
                {''.join(grid_markup)}
                {''.join(line_markup)}
                {''.join(x_labels)}
            </svg>
        </div>
        <div class="chart-legend">{legend}</div>
    </article>'''


def render_bar_chart_card(title: str, subtitle: str, items: list[dict]) -> str:
    if not items:
        return ''

    width, height = 360, 220
    pad_left, pad_right, pad_top, pad_bottom = 16, 16, 16, 42
    plot_width = width - pad_left - pad_right
    plot_height = height - pad_top - pad_bottom
    max_value = max((item['value'] for item in items), default=1) or 1
    slot_width = plot_width / max(1, len(items))
    bar_width = min(42, slot_width * 0.58)

    bars = [f'<line x1="{pad_left}" y1="{height - pad_bottom}" x2="{width - pad_right}" y2="{height - pad_bottom}" stroke="rgba(148, 163, 184, 0.2)" stroke-width="1" />']
    for index, item in enumerate(items):
        x = pad_left + slot_width * index + (slot_width - bar_width) / 2
        bar_height = 0 if item['value'] == 0 else max(10, plot_height * item['value'] / max_value)
        y = height - pad_bottom - bar_height
        label_x = x + bar_width / 2
        bars.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" height="{bar_height:.1f}" rx="12" fill="{item["color"]}" fill-opacity="0.92" />'
        )
        bars.append(
            f'<text x="{label_x:.1f}" y="{y - 6:.1f}" text-anchor="middle" fill="rgba(248, 250, 252, 0.92)" font-size="12">{item["value"]}</text>'
        )
        bars.append(
            f'<text x="{label_x:.1f}" y="{height - 14}" text-anchor="middle" fill="rgba(148, 163, 184, 0.82)" font-size="11">{html.escape(item["label"])}</text>'
        )

    legend = ''.join(
        f'<div class="legend-item"><span class="legend-label"><span class="legend-swatch" style="background:{item["color"]};"></span>{html.escape(item["label"])}</span><span class="legend-value">{item["value"]}</span></div>'
        for item in items
    )
    return f'''<article class="chart-card">
        <h3 class="chart-title">{html.escape(title)}</h3>
        <p class="chart-subtitle">{html.escape(subtitle)}</p>
        <div class="chart-holder">
            <svg class="chart-svg" viewBox="0 0 {width} {height}" preserveAspectRatio="none" role="img" aria-label="{html.escape(title)}">
                {''.join(bars)}
            </svg>
        </div>
        <div class="chart-legend">{legend}</div>
    </article>'''



def render_rank_chart_card(title: str, subtitle: str, items: list[dict], note: str = "") -> str:
    if not items:
        return ''

    max_value = max((item['value'] for item in items), default=1) or 1
    rows = []
    for item in items:
        width = max(1, round(item['value'] / max_value * 100))
        rows.append(
            f'''<a class="topic-rank-item" href="{html.escape(item['href'])}">
            <div class="topic-rank-head">
                <span class="topic-rank-label">{html.escape(item['label'])}</span>
                <span class="topic-rank-value">{item['value']}</span>
            </div>
            <div class="topic-rank-track"><span class="topic-rank-bar" style="--bar-color:{item['color']}; width:{width}%;"></span></div>
        </a>'''
        )

    subtitle_markup = f'\n        <p class="chart-subtitle">{html.escape(subtitle)}</p>' if subtitle else ''
    note_markup = f'<div class="topic-rank-note">{html.escape(note)}</div>' if note else ''
    return f'''<article class="chart-card chart-card--rank">
        <h3 class="chart-title">{html.escape(title)}</h3>{subtitle_markup}
        <div class="topic-rank-list">{''.join(rows)}</div>{note_markup}
    </article>'''

def build_activity_chart(records: list[dict]) -> str:
    buckets: dict[str, dict[str, int]] = {}
    for item in records:
        if item['kind'] not in {'paper', 'member'}:
            continue
        day_key = item['timestamp'].strftime('%Y-%m-%d')
        bucket = buckets.setdefault(day_key, {'paper': 0, 'member': 0})
        bucket[item['kind']] += 1

    recent_days = sorted(buckets.keys())[-8:]
    labels = [datetime.strptime(day, '%Y-%m-%d').strftime('%m-%d') for day in recent_days]
    series = [
        {'name': '论文总结', 'values': [buckets[day]['paper'] for day in recent_days], 'color': '#ff8c42'},
        {'name': '成员进展', 'values': [buckets[day]['member'] for day in recent_days], 'color': '#9b59b6'},
    ]
    return render_line_chart_card('近期学术节奏', '展示最近 8 个更新日的论文总结与成员进展数量变化。', labels, series, wide=True)


def build_topic_chart(domain_cards: list[dict]) -> str:
    labels = {'AI': '人工智能', 'NLP': '自然语言处理', 'ML': '机器学习', 'UX': '用户体验', 'HCI': '人机交互', 'CV': '计算机视觉'}
    items = [
        {'label': f"{item['name']} · {labels[item['name']]}", 'value': item['count'],
         'color': item['accent'], 'href': item['href']}
        for item in sorted(domain_cards, key=lambda card: card['count'], reverse=True)
        if item['count'] > 0
    ]
    return render_rank_chart_card('按研究方向找论文', '', items)


def build_member_activity_chart(member_cards: list[dict]) -> str:
    items = [
        {'label': item['name'], 'value': item['count'], 'color': item['accent']}
        for item in sorted(member_cards, key=lambda card: card['count'], reverse=True)
        if item['count'] > 0
    ]
    return render_bar_chart_card('成员活跃度', '按成员页自动汇总的记录量，方便在首页看到谁最近更新更密集。', items[:6])


def build_ranking_page(records: list[dict]) -> str:
    research_packages = build_research_packages(records)
    gojo_summary_ratings = extract_gojo_summary_ratings(records)
    gojo_rankings = build_gojo_recent_rankings(research_packages, days=3, gojo_summary_ratings=gojo_summary_ratings)
    ranking_markup = render_gojo_ranking_cards(gojo_rankings, show_reason=True)
    ranking_dates = date_window(research_packages, 3)
    scored_count = sum(1 for item in gojo_rankings if item.get('gojo_score') is not None)

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>近 3 天论文排行榜 - 研究所</title>
    <meta name="description" content="最近收录的论文、评分和中文解读。">
    <meta property="og:title" content="近 3 天论文排行榜 - 研究所">
    <meta property="og:description" content="最近收录的论文、评分和中文解读。">
    <meta property="og:image" content="logo.jpg">
    <meta property="og:type" content="website">
    <link rel="icon" href="logo.jpg" type="image/jpeg">
    <link rel="stylesheet" href="site.css?v={ASSET_VERSION}">
</head>
<body class="home-page ranking-page">
    <div class="home-shell">
        <header class="topbar ranking-topbar">
            <a class="brand" href="index.html">
                <img class="brand-mark" src="logo.jpg" alt="" width="48" height="48">
                <div class="brand-copy">
                    <strong>研究所</strong>
                    <span>无量空处</span>
                </div>
            </a>
            <div class="topbar-links">
                <a class="pill-link" href="index.html">返回首页</a>
                <a class="pill-link" href="papers.html">全部论文</a>
                <a class="pill-link" href="starred.html">高星论文</a>
            </div>
{render_language_switch()}        </header>

        <main class="ranking-board" style="--accent:#88ccff;">
            <div class="ranking-board-head">
                <div>
                    <div class="section-kicker">Gojo Ranking</div>
                    <h1>近 3 天论文排行榜</h1>
                    <p>{ranking_dates}</p>
                </div>
                <div class="ranking-board-stats" aria-label="排行榜统计">
                    <span><strong>{len(gojo_rankings)}</strong>收录论文</span>
                    <span><strong>{scored_count}</strong>已评分</span>
                </div>
            </div>

            <div class="research-package-list ranking-board-list">
{ranking_markup}
            </div>
        </main>
    </div>
    <script src="site-i18n.js?v={ASSET_VERSION}"></script>
</body>
</html>
'''


def build_index(records: list[dict], papers: list[dict], domain_cards: list[dict], member_cards: list[dict], starred_entries: list[dict]) -> str:
    research_packages = build_research_packages(records)
    gojo_summary_ratings = extract_gojo_summary_ratings(records)
    gojo_rankings = build_gojo_recent_rankings(research_packages, days=3, gojo_summary_ratings=gojo_summary_ratings)
    gojo_ranking_markup = render_gojo_ranking_cards(gojo_rankings[:5])
    problem_lenses = build_problem_lens_cards(papers)
    problem_lens_markup = render_compact_topic_cards(problem_lenses[:6])
    trend_items = build_trend_filter_cards(papers, days=14)
    trend_filter_markup = render_trend_filter_cards(trend_items)
    topic_chart_markup = build_topic_chart(domain_cards)
    time_search_markup = render_time_search_links()
    member_count = sum(1 for item in records if item['kind'] == 'member')
    focus_cards = [
        {'name': '全部论文', 'href': 'papers.html', 'count': len(papers), 'accent': '#ff8c42'},
        {'name': '高星论文', 'href': 'starred.html', 'count': len(starred_entries), 'accent': '#88ccff'},
        {'name': '研究方向', 'href': '#directions', 'count': len(domain_cards), 'accent': '#f59e0b'},
        {'name': '成员进展', 'href': '#members', 'count': member_count, 'accent': '#9b59b6'},
    ]
    meeting_link = '            <a href="meetings.html">日会记录</a>' if any(item.get('session_type') == 'daily' for item in records) else ''

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>研究所</title>
    <meta name="description" content="人工智能、交互和设计研究的中文解读与原文。">
    <meta property="og:title" content="研究所">
    <meta property="og:description" content="人工智能、交互和设计研究的中文解读与原文。">
    <meta property="og:image" content="logo.jpg">
    <meta property="og:type" content="website">
    <link rel="icon" href="logo.jpg" type="image/jpeg">
    <link rel="stylesheet" href="site.css?v={ASSET_VERSION}">
</head>
<body class="home-page">
    <div class="home-shell">
        <header class="topbar">
            <div class="brand">
                <img class="brand-mark" src="logo.jpg" alt="" width="48" height="48">
                <div class="brand-copy">
                    <strong>研究所</strong>
                    <span>无量空处</span>
                </div>
            </div>
            <form class="topbar-search" id="homeSearchForm" role="search" action="archive.html" method="get">
                <div class="topbar-search-shell">
                    <input id="homeSearchInput" name="search" class="topbar-search-input" type="search" placeholder="搜论文、作者或关键词" aria-label="首页搜索">
                    <button class="topbar-search-button" type="submit" aria-label="提交搜索">
                        <img class="topbar-search-icon" src="search-icon.svg" alt="" aria-hidden="true">
                    </button>
                </div>
            </form>
            <div class="topbar-links">
                <a class="pill-link" href="#recent">榜单</a>
                <a class="pill-link" href="#directions">方向</a>
                <a class="pill-link" href="{SOURCE_PAGES['starred']['file']}">高星</a>
                <a class="pill-link" href="#members">成员</a>
                <a class="pill-link" href="archive.html">归档</a>
            </div>
{render_language_switch()}        </header>

        <section class="hero">
            <div class="hero-panel" style="--accent:#ff6b35;">
                <div class="section-kicker">Research Dashboard</div>
                <div class="hero-copy">
                    <h1>研究所</h1>
                    <p>这里收录了人工智能、交互和设计领域的论文。每篇先讲研究发现，再看作者怎么做、结论有哪些局限。</p>
                </div>
                <div class="hero-actions">
                    <a class="action-link primary" href="ranking.html">查看论文排行榜</a>
                    <a class="action-link secondary" href="{SOURCE_PAGES['starred']['file']}">高星论文</a>
                </div>
            </div>

            <div class="hero-side">
                <div class="hero-panel status-card" style="--accent:#88ccff;">
                    <div class="section-kicker">Snapshot</div>
                    <h2 class="section-title">收录概览</h2>
                    <div class="status-grid">
                        <div class="status-item"><div class="status-value">{len(records)}</div><div class="kpi-label">总记录</div></div>
                        <div class="status-item"><div class="status-value">{len(papers)}</div><div class="kpi-label">论文</div></div>
                        <div class="status-item"><div class="status-value">{member_count}</div><div class="kpi-label">成员记录</div></div>
                        <div class="status-item"><div class="status-value">{records[0]['date'][:10] if records else '-'}</div><div class="kpi-label">最近收录</div></div>
                    </div>
                </div>
            </div>
        </section>

        <section class="section-grid" style="margin-top:22px;">
            <div class="section-panel focus-panel" style="--accent:#ff8c42;">
                <div class="section-kicker">Quick Access</div>
                <h2 class="section-title">快速入口</h2>
                <div class="topic-grid focus-link-list">
{render_topic_cards(focus_cards)}
                </div>
                <a class="focus-archive-link" href="archive.html">查看全部 {len(records)} 条归档</a>
                <div class="time-search">
                    <div class="section-kicker">Time Search</div>
                    <h3 class="time-search-title">按时间回溯</h3>
                    <div class="time-search-links">
{time_search_markup}
                    </div>
                </div>
            </div>
            <div class="section-panel ranking-panel" id="recent" style="--accent:#88ccff;">
                <div class="section-kicker">Gojo Ranking</div>
                <div class="section-title-row">
                    <h2 class="section-title">近 3 天论文排行榜</h2>
                    <a class="section-more-link" href="ranking.html">完整榜单</a>
                </div>
                <p class="panel-subtitle">{date_window(research_packages, 3)}</p>
                <div class="research-package-list">
{gojo_ranking_markup}
                </div>
            </div>
        </section>

        <section class="section-panel direction-radar" id="directions" style="margin-top:22px; --accent:#f59e0b;">
            <div class="section-kicker">Research Radar</div>
            <h2 class="section-title">研究方向雷达</h2>
            <p class="panel-subtitle"><span>近 14 天收录</span> · {date_window(papers, 14)} · <span>增减与前 14 天相比</span></p>
            <div class="trend-filter-strip">
{trend_filter_markup}
            </div>
            <div class="direction-radar-grid">
                <div class="direction-chart">
{topic_chart_markup}
                </div>
                <div class="direction-groups">
                    <div class="direction-group">
                        <h3 class="direction-group-title">按问题找论文</h3>
                        <div class="direction-card-list">
{problem_lens_markup}
                        </div>
                    </div>
                </div>
            </div>
        </section>

        <section class="section-panel" id="members" style="margin-top:22px; --accent:#9b59b6;">
            <div class="section-kicker">Members</div>
            <h2 class="section-title">研究角色</h2>
            <div class="member-grid">
{render_member_cards(member_cards)}
            </div>
        </section>

        <footer class="footer-note">
            <a href="discussion.html">周会讨论</a>
{meeting_link}
            <a href="upgrades.html">升级迭代</a>
            <a href="archive.html">全部归档</a>
        </footer>
    </div>
    <script src="site-index.js?v={ASSET_VERSION}"></script>
    <script src="site-i18n.js?v={ASSET_VERSION}"></script>
</body>
</html>
'''



def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding='utf-8')


def main() -> None:
    global SOURCE_ROOT, PROJECT_ROOT, APP_CONFIG
    SOURCE_ROOT, PROJECT_ROOT, APP_CONFIG = resolve_paths()
    raw = load_records()
    # Standalone imports may not have an editorial catalog yet.
    catalog = SCRIPT_DIR / 'readings.json'
    edits = json.loads(catalog.read_text(encoding='utf-8')) if catalog.is_file() else {}
    records = edit_readings(raw, edits)
    papers = [item for item in records if item['kind'] == 'paper']
    starred_entries = build_starred_entries(records)
    if edits:
        starred_entries = published_stars(starred_entries, papers)
    upgrades = [item for item in records if item['kind'] == 'upgrade']
    discussions = [item for item in records if item['kind'] == 'discussion']

    meetings = [item for item in records if item.get('session_type') == 'daily']
    for meeting in meetings:
        meeting['members_today'] = {row['member'] for row in records if row.get('member') and row['date'][:10] == meeting['date'][:10]}
    if any(row.get('session_type') == 'daily' for row in raw):
        write_text(PROJECT_ROOT / 'meetings.html', build_detail_page('日会记录', '每日学习与讨论记录', '#88ccff', meetings))

    if CHECK_QUALITY:
        reports = check_all_papers(raw, SOURCE_ROOT)
        print_quality_report(reports)
        save_quality_json(reports, PROJECT_ROOT / 'quality-report.json')
        print(f'质量报告已保存至: {PROJECT_ROOT / "quality-report.json"}')

    latest_paper_date = max((paper['date'] for paper in papers), default='')
    domain_cards = []
    for domain, meta in DOMAIN_META.items():
        items = domain_records(domain, papers)
        domain_cards.append({'name': domain, 'href': meta['file'], 'count': len(items), 'accent': meta['accent'], 'desc': meta['desc']})
        write_text(PROJECT_ROOT / meta['file'], build_detail_page(domain, f"{meta['desc']} 共 {len(items)} 条。", meta['accent'], items, latest_paper_date=latest_paper_date))

    strategies = collect_strategies(records)

    member_cards = []
    for name, meta in MEMBER_META.items():
        items = [item for item in records if item['member'] == name]
        member_strategies = strategies.get(name, [])
        member_cards.append({'name': name, 'href': f'{name}.html', 'count': len(items), 'image': meta['image'], 'accent': meta['accent'], 'role': meta['role'], 'desc': f'来自源目录的 {len(items)} 条能力进化记录，按时间倒序排列。'})
        write_text(PROJECT_ROOT / f'{name}.html', build_detail_page(name, f'来自源目录的 {len(items)} 条能力进化记录，按时间倒序排列。', meta['accent'], items, cover_image=meta['image'], strategies=member_strategies))

    write_text(PROJECT_ROOT / SOURCE_PAGES['archive']['file'], build_detail_page(SOURCE_PAGES['archive']['title'], f"{SOURCE_PAGES['archive']['desc']} 共 {len(records)} 条。", SOURCE_PAGES['archive']['accent'], records))
    write_text(PROJECT_ROOT / SOURCE_PAGES['paper']['file'], build_detail_page(SOURCE_PAGES['paper']['title'], f"{SOURCE_PAGES['paper']['desc']} 共 {len(papers)} 条。", SOURCE_PAGES['paper']['accent'], papers))
    write_text(PROJECT_ROOT / SOURCE_PAGES['starred']['file'], build_detail_page(SOURCE_PAGES['starred']['title'], f"{SOURCE_PAGES['starred']['desc']} 当前共 {len(starred_entries)} 篇。", SOURCE_PAGES['starred']['accent'], starred_entries))
    write_text(PROJECT_ROOT / SOURCE_PAGES['upgrade']['file'], build_detail_page(SOURCE_PAGES['upgrade']['title'], f"{SOURCE_PAGES['upgrade']['desc']} 共 {len(upgrades)} 条。", SOURCE_PAGES['upgrade']['accent'], upgrades))
    write_text(PROJECT_ROOT / SOURCE_PAGES['discussion']['file'], build_detail_page(SOURCE_PAGES['discussion']['title'], f"{SOURCE_PAGES['discussion']['desc']} 共 {len(discussions)} 条。", SOURCE_PAGES['discussion']['accent'], discussions))
    write_text(PROJECT_ROOT / 'index.html', build_index(records, papers, domain_cards, member_cards, starred_entries))
    write_text(PROJECT_ROOT / 'ranking.html', build_ranking_page(records))
    print(f'Generated {len(records)} records from {SOURCE_ROOT}')


if __name__ == '__main__':
    main()
