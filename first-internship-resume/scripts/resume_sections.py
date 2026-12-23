"""Prepare the seven sections of a standard resume without inventing content."""

HEADINGS = {
    "zh": ("个人信息", "求职意向", "教育经历", "实习经历", "项目经历", "竞赛荣誉", "技能"),
    "en": ("Personal Information", "Target Role", "Education", "Internship Experience",
           "Projects", "Competitions and Honors", "Skills"),
}


def standard_sections(markdown, language):
    headings = HEADINGS[language]
    sections = {heading: [] for heading in headings}
    current = None
    for raw in markdown.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            current = line[3:].strip()
            if current not in sections:
                raise ValueError(f"未识别的标准栏目：{current}")
        elif line:
            if current is None or line.startswith("# "):
                raise ValueError("整份稿请从二级栏目标题开始，姓名与联系方式放进个人信息栏。")
            sections[current].append(line)
    return sections


def standard_markdown(markdown, language):
    return "\n\n".join("\n".join([f"## {heading}", *lines])
                       for heading, lines in standard_sections(markdown, language).items())
