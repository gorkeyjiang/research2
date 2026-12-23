"""预置知识点树 + 默认学生。知识点树让 LLM 打标签时“优先从候选里选”，保证薄弱点统计口径一致。"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..settings import get_settings
from .models import KnowledgePoint, Student

TAXONOMY: dict[str, dict[str, list[str]]] = {
    "chinese": {
        "字词": ["拼音与声调", "字形与错别字", "词语理解与运用", "近义词与反义词", "成语与俗语", "多音字与多义字"],
        "句子": ["病句修改", "句式转换", "修辞手法", "标点符号", "关联词与造句", "仿写与扩写"],
        "阅读理解": ["记叙文阅读", "说明文阅读", "古诗文阅读", "信息提取与概括", "中心思想与情感", "词句赏析"],
        "写作": ["审题立意", "选材与结构", "细节描写", "语言表达", "开头与结尾"],
        "积累": ["古诗文默写", "文学常识", "名著阅读", "日积月累"],
    },
    "math": {
        "数与运算": ["整数运算", "小数运算", "分数运算", "四则混合运算", "简便运算", "估算与近似"],
        "代数": ["用字母表示数", "方程与等式", "比与比例", "一元一次方程", "二元一次方程组", "不等式", "因式分解"],
        "图形与几何": ["平面图形认识", "周长与面积", "立体图形与体积", "图形的运动", "角与三角形", "圆"],
        "统计与概率": ["数据收集与整理", "统计图表", "平均数与中位数", "可能性"],
        "应用题": ["行程问题", "工程问题", "浓度问题", "和差倍问题", "分数百分数应用题", "方程应用题"],
        "数感与思维": ["找规律", "逻辑推理", "计数问题", "数论初步"],
    },
    "english": {
        "词汇": ["单词拼写", "词义辨析", "词形变化", "固定搭配", "构词法"],
        "语法": ["时态", "名词与冠词", "代词", "形容词与副词", "介词", "句子结构", "主谓一致", "非谓语动词"],
        "句型与交际": ["日常交际用语", "疑问句与否定句", "祈使句与感叹句", "感叹句与从句"],
        "阅读": ["细节理解", "推理判断", "主旨大意", "词义猜测"],
        "写作": ["句子写作", "短文写作", "书面表达规范"],
        "听力与语音": ["字母与发音规则", "辨音", "听力信息获取"],
    },
    "science": {
        "物质科学": ["物质的性质", "水与空气", "力与运动", "简单机械", "电与磁", "能量与热", "声与光"],
        "生命科学": ["植物", "动物", "人体与健康", "生态系统", "细胞与微生物", "遗传与进化"],
        "地球与宇宙": ["天气与气候", "地球与地形", "岩石与土壤", "太阳系与星空", "水资源与环境保护"],
        "科学探究": ["实验设计与操作", "观察与记录", "变量与对照实验", "数据分析与结论"],
        "物理": ["力学", "电学", "光学", "热学", "声学", "压强与浮力"],
        "化学": ["物质构成", "化学变化", "常见物质", "化学实验与安全", "化学方程式"],
        "生物": ["细胞与生物体", "遗传与变异", "生物与环境", "人体生理"],
        "地理": ["地球与地图", "气候与地形", "人口与资源"],
    },
}


def seed_knowledge_points(session: Session) -> int:
    count = session.scalar(select(func.count()).select_from(KnowledgePoint)) or 0
    if count > 0:
        return 0
    created = 0
    for subject, groups in TAXONOMY.items():
        for group_name, points in groups.items():
            group = KnowledgePoint(subject=subject, name=group_name, description="", aliases=[])
            session.add(group)
            session.flush()
            created += 1
            for point_name in points:
                session.add(
                    KnowledgePoint(
                        subject=subject,
                        name=point_name,
                        parent_id=group.id,
                        description="",
                        aliases=[],
                    )
                )
                created += 1
    return created


def seed_student(session: Session) -> Student:
    student = session.scalars(select(Student).order_by(Student.id)).first()
    if student is not None:
        return student
    settings = get_settings()
    student = Student(name=settings.student_name or "小朋友", grade=settings.student_grade or "")
    session.add(student)
    session.flush()
    return student


def seed_all(session: Session) -> None:
    seed_knowledge_points(session)
    seed_student(session)
