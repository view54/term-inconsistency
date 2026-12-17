import re
import streamlit as st

st.set_page_config(page_title="机翻术语不一致检测器", layout="wide")
st.title("机翻术语不一致检测器")
st.caption("面向译后编辑的机翻术语一致性审计小工具：自动定位术语译法变化路径并生成审校问题清单。")

DEFAULT_TERMS = """边缘计算 → edge computing | edge calculation | peripheral computing
低延迟传输 → low-latency transmission
异构算力 → heterogeneous computing power"""

DEFAULT_TARGET = """With the rapid development of edge computing, factories require low-latency transmission to connect machines in real time.
However, edge calculation brings new challenges to existing networks.
To handle massive data, heterogeneous computing power is deployed near the workshop, which further reduces response time.
In addition, peripheral computing nodes help balance the load across different production lines."""

st.subheader("1. 输入术语表（格式：源术语 → 标准译法 | 变体1 | 变体2）")
terms_text = st.text_area("术语对", DEFAULT_TERMS, height=120)
st.caption("提示：变体项可选；填了变体后，工具会把它们作为该术语的疑似不一致译法来定位。")

col1, col2 = st.columns(2)
with col1:
    source_text = st.text_area(
        "原文（可选，用于对照段落）",
        "边缘计算与低延迟传输在智能制造中至关重要。异构算力与边缘计算节点共同支撑产线实时响应。",
        height=150,
    )
with col2:
    target_text = st.text_area("机翻译文", DEFAULT_TARGET, height=150)


def parse_terms(text):
    terms = []
    for line in text.strip().splitlines():
        if "→" not in line:
            continue
        src, rhs = line.split("→", 1)
        src = src.strip()
        parts = [p.strip() for p in rhs.split("|") if p.strip()]
        if src and parts:
            standard = parts[0]
            variants = parts[1:]
            terms.append({"source": src, "standard": standard, "variants": variants})
    return terms


def split_sentences(text):
    parts = re.split(r"(?<=[.!?。！？\n])\s*", text.strip())
    return [p.strip() for p in parts if p.strip()]


def count_exact(phrase, text):
    pattern = re.compile(r"(?<![A-Za-z-])" + re.escape(phrase) + r"(?![A-Za-z-])", re.IGNORECASE)
    return len(pattern.findall(text))


def inspect_term(term, all_terms, target_text):
    sentences = split_sentences(target_text)
    hits = []
    other_standards = [
        t["standard"] for t in all_terms if t["source"] != term["source"]
    ]

    for idx, sent in enumerate(sentences, 1):
        clean_sent = sent
        for other in other_standards:
            clean_sent = re.sub(re.escape(other), " ", clean_sent, flags=re.IGNORECASE)

        standard_hits = count_exact(term["standard"], clean_sent)
        if standard_hits > 0:
            hits.append({"sent": idx, "status": "match", "found": term["standard"], "text": sent})

        for var in term["variants"]:
            var_hits = count_exact(var, clean_sent)
            if var_hits > 0:
                hits.append({"sent": idx, "status": "variant", "found": var, "text": sent})

    return hits


if st.button("开始检查术语一致性", type="primary"):
    terms = parse_terms(terms_text)
    if not terms:
        st.warning("请至少输入一条有效术语（格式：源术语 → 标准译法）。")
    elif not target_text.strip():
        st.warning("请粘贴机翻译文。")
    else:
        st.subheader("2. 术语一致性审计结果")
        issue_list = []
        consistent_count = 0
        inconsistent_count = 0
        missing_count = 0

        for term in terms:
            src = term["source"]
            std = term["standard"]
            hits = inspect_term(term, terms, target_text)
            match_hits = [h for h in hits if h["status"] == "match"]
            variant_hits = [h for h in hits if h["status"] == "variant"]

            with st.container(border=True):
                st.markdown(f"**源术语：{src}** ｜ **标准译法：** `{std}`")

                if not hits:
                    missing_count += 1
                    st.error("❌ 状态：未检出（漏译或译法完全偏离）")
                    issue_list.append(f"[漏译/偏离] 源术语“{src}”标准译法“{std}”在译文中未检出。")

                elif variant_hits:
                    inconsistent_count += 1
                    st.warning("⚠️ 状态：发现术语不一致（存在多种译法）")

                    by_sent = {}
                    for h in sorted(hits, key=lambda x: x["sent"]):
                        by_sent.setdefault(h["sent"], []).append(h)

                    path_steps = []
                    for sent_no in sorted(by_sent.keys()):
                        items = by_sent[sent_no]
                        for item in items:
                            if item["status"] == "match":
                                path_steps.append(f"第{sent_no}句：{item['found']} ✅")
                            else:
                                path_steps.append(f"第{sent_no}句：{item['found']} ⚠️")
                                issue_list.append(
                                    f"[术语不一致] 源术语“{src}”标准译法“{std}”，第{sent_no}句出现变体“{item['found']}”，建议统一。"
                                )
                    st.markdown("**译法变化路径：** " + " → ".join(path_steps))
                    for h in variant_hits:
                        st.caption(f"定位第{h['sent']}句：{h['text']}")

                else:
                    consistent_count += 1
                    st.success(f"✅ 状态：一致（共出现 {len(match_hits)} 次，均为标准译法）")

        st.divider()
        st.markdown(f"**汇总：** 一致 {consistent_count} 项 ｜ 不一致 {inconsistent_count} 项 ｜ 缺失/偏离 {missing_count} 项")

        if issue_list:
            st.subheader("3. 译后编辑问题清单（可直接复制/下载）")
            issue_text = "【术语一致性问题清单】\n" + "\n".join(f"{i+1}. {item}" for i, item in enumerate(issue_list))
            st.code(issue_text, language="text")
            st.download_button(
                "下载问题清单 (.txt)",
                data=issue_text.encode("utf-8"),
                file_name="terminology_issues.txt",
                mime="text/plain",
            )
        else:
            st.info("未发现术语一致性问题。")