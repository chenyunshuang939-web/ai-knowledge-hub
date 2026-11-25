"""幂等迁移脚本：将知识库分类与标签收敛升级为「格物→正心→明辨→经世→笃行→悟道」六阶自我完善体系。

用法：
    backend\\venv\\Scripts\\python.exe backend/scripts/migrate_taxonomy_v2.py
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from db import ensure_schema, get_db_connection  # noqa: E402
from services.chunker import sync_resource_chunks  # noqa: E402

NEW_CATEGORIES = [
    ("格物 · 世界规律", "看穿世界如何运转的底层法则、数理直觉与第一性原理，避免在违背规律的方向上盲目努力。", 1),
    ("正心 · 自我与心智", "理解大脑运作、识别认知偏差、调节情绪与建立亲密连接，先稳住内在操作系统。", 2),
    ("明辨 · 思维与决策", "在信息不完备与不确定中调用概率、逆向、逻辑与清晰表达工具，提高人生决策胜率。", 3),
    ("经世 · 社会与财富", "看清经济周期、金钱心理、组织协作与社会运行规则，在时代潮水中找准自己的生态位。", 4),
    ("笃行 · 人生工程", "将抽象道理落地为生涯规划、深度工作、学习科学、硬核工程与睡眠精力系统，解决知行断层。", 5),
    ("悟道 · 文明与意义", "从东西方哲学原典、历史周期与生死追问中建立超越短期焦虑的长期坐标与精神锚点。", 6),
]

# 12 个纵向核心主题标签 + 8 个横向状态/形态交叉标签
NEW_TAGS = [
    # 纵向核心主题（紧扣六阶阶梯，允许跨大类）
    ("底层数理与科学", "数学直觉、物理法则与科学方法论，夯实理解世界的客观基石。", ["格物 · 世界规律", "明辨 · 思维与决策"]),
    ("工程与效率基石", "编程自动化、计算机底层原理与系统化工具链。", ["格物 · 世界规律", "笃行 · 人生工程"]),
    ("心智秩序与情绪", "认知偏差觉察、自我关怀与情绪稳定，升级内在操作系统。", ["正心 · 自我与心智", "悟道 · 文明与意义"]),
    ("亲密关系与沟通", "化解冲突、非暴力沟通与深度情感连接。", ["正心 · 自我与心智", "经世 · 社会与财富"]),
    ("思维模型与决策", "第一性原理、逆向思维、二阶思维与贝叶斯概率更新。", ["明辨 · 思维与决策", "格物 · 世界规律"]),
    ("写作与清晰表达", "通过结构化写作倒逼深度思考与有效传递观点。", ["明辨 · 思维与决策", "笃行 · 人生工程"]),
    ("经济周期与财富", "理解金钱心理、价值创造、经济学直觉与长期复利。", ["经世 · 社会与财富", "明辨 · 思维与决策"]),
    ("社会协作与组织", "社会规范、组织时间表与群体协作的真实运行规律。", ["经世 · 社会与财富", "悟道 · 文明与意义"]),
    ("专注力与精力系统", "保护连续深度工作、克服拖延、数字极简与科学睡眠。", ["笃行 · 人生工程", "正心 · 自我与心智"]),
    ("学习科学与知识管理", "深度阅读、间隔重复长期记忆与常青笔记系统。", ["笃行 · 人生工程", "明辨 · 思维与决策"]),
    ("生涯设计与长期主义", "职业方向选择、高影响力工作与原子习惯长期复利。", ["笃行 · 人生工程", "经世 · 社会与财富"]),
    ("哲学原典与意义", "东西方哲学原典、历史纵深与生死意义终极追问。", ["悟道 · 文明与意义", "正心 · 自我与心智"]),
    # 横向状态/阶段索引（4 个）
    ("迷茫期破局", "【状态】处于方向不明、内耗迷茫阶段时优先切入的指引内容。", ["正心 · 自我与心智", "笃行 · 人生工程", "悟道 · 文明与意义"]),
    ("重大抉择", "【状态】面临职业转型、重要取舍或复杂风险决策时的破局参考。", ["明辨 · 思维与决策", "经世 · 社会与财富", "笃行 · 人生工程"]),
    ("逆境重塑", "【状态】遭遇挫败、冲突或外部失控打击时的情绪托底与复原指南。", ["正心 · 自我与心智", "悟道 · 文明与意义"]),
    ("从0到1起步", "【状态】零基础攻克硬核学科、技能或养成新习惯的入门路线。", ["格物 · 世界规律", "笃行 · 人生工程"]),
    # 横向知识形态索引（4 个）
    ("底层公理", "【形态】跨时代几乎不变的客观规律与第一性原理。", ["格物 · 世界规律", "经世 · 社会与财富"]),
    ("思维模型", "【形态】可直接套用在现实问题上的结构化分析工具。", ["明辨 · 思维与决策", "格物 · 世界规律"]),
    ("经典原典", "【形态】历经时间检验的东西方思想原典与核心导读。", ["悟道 · 文明与意义", "正心 · 自我与心智"]),
    ("反常识洞察", "【形态】打破大众直觉与固有偏见的锋利视角。", ["明辨 · 思维与决策", "正心 · 自我与心智", "经世 · 社会与财富"]),
]

LEGACY_TAG_MAP = {
    "数学": ["底层数理与科学"],
    "线性代数": ["底层数理与科学", "从0到1起步"],
    "数学分析": ["底层数理与科学", "从0到1起步"],
    "概率与统计": ["底层数理与科学", "思维模型与决策", "底层公理"],
    "物理": ["底层数理与科学", "底层公理"],
    "量子物理": ["底层数理与科学", "底层公理"],
    "科学方法论": ["底层数理与科学", "底层公理"],
    "Python": ["工程与效率基石", "从0到1起步"],
    "数据结构与算法": ["工程与效率基石", "从0到1起步"],
    "系统架构与工程": ["工程与效率基石", "从0到1起步"],
    "情绪与自我认知": ["心智秩序与情绪"],
    "自我": ["心智秩序与情绪", "迷茫期破局"],
    "认知偏差": ["心智秩序与情绪", "思维模型与决策", "反常识洞察"],
    "亲密关系与沟通": ["亲密关系与沟通"],
    "非暴力沟通与谈判": ["亲密关系与沟通", "逆境重塑"],
    "决策与思维模型": ["思维模型与决策", "思维模型"],
    "写作与表达": ["写作与清晰表达"],
    "个人财务与投资": ["经济周期与财富", "底层公理"],
    "经济学直觉": ["经济周期与财富", "底层公理"],
    "组织与管理": ["社会协作与组织"],
    "社会学观察": ["社会协作与组织", "反常识洞察"],
    "世界": ["社会协作与组织", "底层公理"],
    "注意力管理": ["专注力与精力系统"],
    "拖延与行动力": ["专注力与精力系统", "从0到1起步"],
    "极简与数字断舍离": ["专注力与精力系统", "反常识洞察"],
    "精力与睡眠": ["专注力与精力系统"],
    "深度阅读": ["学习科学与知识管理"],
    "个人知识工具": ["学习科学与知识管理"],
    "职业选择": ["生涯设计与长期主义", "重大抉择", "迷茫期破局"],
    "习惯与长期主义": ["生涯设计与长期主义", "专注力与精力系统"],
    "阳明哲学": ["哲学原典与意义", "逆境重塑"],
    "佛学": ["哲学原典与意义", "逆境重塑"],
    "道家思想": ["哲学原典与意义"],
    "斯多葛哲学": ["哲学原典与意义", "逆境重塑"],
    "存在主义与人生意义": ["哲学原典与意义", "迷茫期破局"],
    "历史与周期": ["哲学原典与意义", "经济周期与财富"],
}

TITLE_EXTRA_TAGS = {
    "传习录": ["经典原典"],
    "金刚般若波罗蜜经": ["经典原典"],
    "道德经": ["经典原典"],
    "论语": ["经典原典"],
    "庄子": ["经典原典"],
    "保持你的身份认同小而轻": ["反常识洞察"],
    "创造者的时间表": ["反常识洞察", "思维模型"],
    "不是“非做不可”": ["重大抉择", "反常识洞察"],
    "如何虚度时间与金钱": ["反常识洞察", "重大抉择"],
    "金钱心理学": ["反常识洞察"],
    "自我关怀": ["逆境重塑", "迷茫期破局"],
    "末日四骑士": ["逆境重塑"],
    "第一性原理": ["底层公理", "思维模型"],
    "逆向思维": ["重大抉择", "思维模型"],
    "二阶思维": ["重大抉择", "思维模型"],
    "原子习惯": ["从0到1起步"],
    "死亡": ["迷茫期破局"],
}


def migrate():
    ensure_schema()
    valid_new_tag_names = {t[0] for t in NEW_TAGS}

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            # 1) 读取每篇现有资源及其标签，按映射规则生成新标签集合
            cur.execute(
                """
                SELECT r.id, r.title,
                       COALESCE(ARRAY_AGG(t.name) FILTER (WHERE t.name IS NOT NULL), '{}'::text[])
                FROM resources r
                LEFT JOIN resource_tags rt ON rt.resource_id = r.id
                LEFT JOIN tags t ON t.id = rt.tag_id
                GROUP BY r.id
                ORDER BY r.id ASC
                """
            )
            resource_rows = cur.fetchall()

            remapped: dict[int, list[str]] = {}
            for rid, title, old_tags in resource_rows:
                new_set: list[str] = []
                for ot in old_tags:
                    if ot in valid_new_tag_names:
                        new_set.append(ot)
                    elif ot in LEGACY_TAG_MAP:
                        new_set.extend(LEGACY_TAG_MAP[ot])
                for kw, extras in TITLE_EXTRA_TAGS.items():
                    if kw in title:
                        new_set.extend(extras)
                deduped = list(dict.fromkeys(t for t in new_set if t in valid_new_tag_names))
                if not deduped:
                    deduped = ["哲学原典与意义"]
                remapped[rid] = deduped

            # 2) 重建 6 个核心大类与 20 个收敛标签（保留全部资源、评分、评论、收藏）
            cur.execute("DELETE FROM category_tags")
            cur.execute("DELETE FROM resource_tags")
            cur.execute("DELETE FROM categories")
            cur.execute("DELETE FROM tags")

            cat_ids: dict[str, int] = {}
            for name, desc, order in NEW_CATEGORIES:
                cur.execute(
                    "INSERT INTO categories (name, description, sort_order) VALUES (%s, %s, %s) RETURNING id",
                    (name, desc, order),
                )
                cat_ids[name] = cur.fetchone()[0]

            tag_ids: dict[str, int] = {}
            for name, desc, cat_names in NEW_TAGS:
                cur.execute(
                    "INSERT INTO tags (name, description) VALUES (%s, %s) RETURNING id",
                    (name, desc),
                )
                tid = cur.fetchone()[0]
                tag_ids[name] = tid
                for cn in cat_names:
                    cur.execute(
                        "INSERT INTO category_tags (category_id, tag_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (cat_ids[cn], tid),
                    )

            # 3) 回填每篇资源的新标签关联与 resources.tags 数组，并重建上下文切片
            for rid, new_tags in remapped.items():
                cur.execute("UPDATE resources SET tags = %s WHERE id = %s", (new_tags, rid))
                for tname in new_tags:
                    cur.execute(
                        "INSERT INTO resource_tags (resource_id, tag_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (rid, tag_ids[tname]),
                    )
                sync_resource_chunks(cur, rid)

        conn.commit()

    print(f"Migrated {len(remapped)} resources into {len(NEW_CATEGORIES)} stages and {len(NEW_TAGS)} tags.")


if __name__ == "__main__":
    migrate()
