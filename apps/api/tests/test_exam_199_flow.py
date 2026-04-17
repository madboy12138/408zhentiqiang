import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.services import subjective_grading_service
from app.services.subjective_grading_service import run_subjective_grading_for_session
from tests.support import ExamAwareClient, build_question


class Exam199FlowTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="exam-199-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        self.original_subjective_session_local = subjective_grading_service.SessionLocal
        subjective_grading_service.SessionLocal = self.SessionLocal
        Base.metadata.create_all(bind=self.engine)
        self._seed_questions()

        self.app = FastAPI()
        self.app.include_router(api_router, prefix=settings.api_v1_prefix)

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        self.app.dependency_overrides[get_db] = override_get_db
        self.client = ExamAwareClient(TestClient(self.app), exam_code="199")

    def tearDown(self) -> None:
        self.client.close()
        self.engine.dispose()
        subjective_grading_service.SessionLocal = self.original_subjective_session_local
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def _seed_questions(self) -> None:
        with self.SessionLocal() as db:
            db.add_all(
                [
                    build_question(
                        question_uid="q_exam_199_2026_1",
                        exam_code="199",
                        year=2026,
                        question_id=1,
                        type="choice",
                        subject="math",
                        title="199 联调卷·函数值计算",
                        stem="已知函数 f(x)=2x+4，则 f(5)=（ ）。",
                        analysis="代入 x=5 可得 14。",
                        point_ids=["199-MATH-1-1"],
                        options=[
                            {"key": "A", "text": "12"},
                            {"key": "B", "text": "14"},
                            {"key": "C", "text": "16"},
                            {"key": "D", "text": "18"},
                        ],
                        answer="B",
                        sub_questions=[],
                        score=18,
                    ),
                    build_question(
                        question_uid="q_exam_199_2026_2",
                        exam_code="199",
                        year=2026,
                        question_id=2,
                        type="choice",
                        subject="math",
                        title="199 联调卷·等差数列求和",
                        stem="等差数列 2,4,6,8 的和为（ ）。",
                        analysis="直接相加得 20。",
                        point_ids=["199-MATH-1-2"],
                        options=[
                            {"key": "A", "text": "18"},
                            {"key": "B", "text": "20"},
                            {"key": "C", "text": "22"},
                            {"key": "D", "text": "24"},
                        ],
                        answer="B",
                        sub_questions=[],
                        score=19,
                    ),
                    build_question(
                        question_uid="q_exam_199_2026_3",
                        exam_code="199",
                        year=2026,
                        question_id=3,
                        type="choice",
                        subject="math",
                        title="199 联调卷·基础概率",
                        stem="一枚均匀硬币连续抛掷两次，恰有一次正面朝上的概率为（ ）。",
                        analysis="样本空间共有 4 种等可能结果，其中 2 种满足条件。",
                        point_ids=["199-MATH-2-1"],
                        options=[
                            {"key": "A", "text": "1/3"},
                            {"key": "B", "text": "1/2"},
                            {"key": "C", "text": "2/3"},
                            {"key": "D", "text": "3/4"},
                        ],
                        answer="B",
                        sub_questions=[],
                        score=19,
                    ),
                    build_question(
                        question_uid="q_exam_199_2026_4",
                        exam_code="199",
                        year=2026,
                        question_id=4,
                        type="choice",
                        subject="math",
                        title="199 联调卷·平均数判断",
                        stem="某小组四人的成绩分别为 6、7、8、7，则其平均分为（ ）。",
                        analysis="平均分为 7。",
                        point_ids=["199-MATH-3-1"],
                        options=[
                            {"key": "A", "text": "6"},
                            {"key": "B", "text": "7"},
                            {"key": "C", "text": "8"},
                            {"key": "D", "text": "9"},
                        ],
                        answer="B",
                        sub_questions=[],
                        score=19,
                    ),
                    build_question(
                        question_uid="q_exam_199_2026_5",
                        exam_code="199",
                        year=2026,
                        question_id=5,
                        type="choice",
                        subject="logic",
                        title="199 联调卷·必要条件推理",
                        stem="项目通过评审的必要条件是提交完整材料。由此可以推出（ ）。",
                        analysis="通过评审可以推出已经提交完整材料。",
                        point_ids=["199-LOGIC-1-1"],
                        options=[
                            {"key": "A", "text": "只要项目通过评审，就一定已经提交完整材料。"},
                            {"key": "B", "text": "如果项目未通过评审，那么一定没有提交完整材料。"},
                            {"key": "C", "text": "只要提交完整材料，项目就一定会通过评审。"},
                            {"key": "D", "text": "没有提交完整材料，也可能通过评审。"},
                        ],
                        answer="A",
                        sub_questions=[],
                        score=15,
                    ),
                    build_question(
                        question_uid="q_exam_199_2026_6",
                        exam_code="199",
                        year=2026,
                        question_id=6,
                        type="choice",
                        subject="logic",
                        title="199 联调卷·选言推理",
                        stem="小李或小王会到场；如果小王到场，则会议室会提前开启。现知会议室并未提前开启。由此可知（ ）。",
                        analysis="由逆否可得小王未到场，再由选言推出小李到场。",
                        point_ids=["199-LOGIC-1-2"],
                        options=[
                            {"key": "A", "text": "小李已经到场。"},
                            {"key": "B", "text": "小王已经到场。"},
                            {"key": "C", "text": "小王没有到场。"},
                            {"key": "D", "text": "小李和小王都没有到场。"},
                        ],
                        answer="A",
                        sub_questions=[],
                        score=15,
                    ),
                    build_question(
                        question_uid="q_exam_199_2026_7",
                        exam_code="199",
                        year=2026,
                        question_id=7,
                        type="choice",
                        subject="logic",
                        title="199 联调卷·加强论证",
                        stem="某经理认为：引入自动报表系统可以显著提升团队效率。以下哪项最能加强该观点？",
                        analysis="直接说明汇总数据时间缩短最能加强。",
                        point_ids=["199-LOGIC-2-1"],
                        options=[
                            {"key": "A", "text": "新系统上线后，员工培训时间有所增加。"},
                            {"key": "B", "text": "过去一年中，公司同时优化了绩效考核制度。"},
                            {"key": "C", "text": "引入自动报表后，部门每周汇总数据所需时间明显缩短。"},
                            {"key": "D", "text": "有些员工仍更喜欢使用旧表格处理数据。"},
                        ],
                        answer="C",
                        sub_questions=[],
                        score=15,
                    ),
                    build_question(
                        question_uid="q_exam_199_2026_8",
                        exam_code="199",
                        year=2026,
                        question_id=8,
                        type="choice",
                        subject="logic",
                        title="199 联调卷·论证错误识别",
                        stem="某人说：自从公司搬到新办公楼后，营业额持续增长，可见新办公楼是营业额增长的原因。该论证最可能犯了什么错误？",
                        analysis="把相关关系误当成因果关系。",
                        point_ids=["199-LOGIC-2-2"],
                        options=[
                            {"key": "A", "text": "把相关关系误当成因果关系。"},
                            {"key": "B", "text": "将整体性质简单套用于部分。"},
                            {"key": "C", "text": "混淆必要条件与充分条件。"},
                            {"key": "D", "text": "诉诸权威而完全不提供事实依据。"},
                        ],
                        answer="A",
                        sub_questions=[],
                        score=15,
                    ),
                    build_question(
                        question_uid="q_exam_199_2026_31",
                        exam_code="199",
                        year=2026,
                        question_id=31,
                        type="subjective",
                        subject="writing",
                        title="199 联调卷·论证有效性分析",
                        stem="请分析下述论证中存在的主要漏洞，并说明理由。",
                        analysis="重点识别样本偏差、因果推断和过度概括等问题。",
                        point_ids=["199-WR-1-1"],
                        options=[],
                        answer="可从概括原论证、识别漏洞、说明其削弱作用三个层面展开。",
                        sub_questions=[{"id": 1, "stem": "完成一篇论证有效性分析短文。"}],
                        question_type="essay",
                        score=30,
                        grading_rubric={
                            "templateKey": "essay_rubric",
                            "templateVersion": "v1",
                            "version": "v2",
                            "status": "published",
                            "totalScore": 30,
                            "subQuestions": [
                                {
                                    "label": "审题立意",
                                    "prompt": "准确识别原论证的中心结论与主要漏洞。",
                                    "questionType": "reasoning",
                                    "maxScore": 8,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "识别漏洞",
                                            "maxScore": 8,
                                            "description": "指出关键漏洞。"
                                        }
                                    ],
                                },
                                {
                                    "label": "结构组织",
                                    "prompt": "分析顺序清楚，层次稳定。",
                                    "questionType": "reasoning",
                                    "maxScore": 7,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "层次安排",
                                            "maxScore": 7,
                                            "description": "先概括再分析。"
                                        }
                                    ],
                                },
                                {
                                    "label": "论证内容",
                                    "prompt": "说明漏洞为何削弱原结论。",
                                    "questionType": "reasoning",
                                    "maxScore": 10,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "分析充分",
                                            "maxScore": 10,
                                            "description": "能说明漏洞与结论的关系。"
                                        }
                                    ],
                                },
                                {
                                    "label": "语言表达",
                                    "prompt": "表达清楚，书面分析文体稳定。",
                                    "questionType": "reasoning",
                                    "maxScore": 5,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "表达清楚",
                                            "maxScore": 5,
                                            "description": "语言通顺。"
                                        }
                                    ],
                                },
                            ],
                        },
                    ),
                    build_question(
                        question_uid="q_exam_199_2026_32",
                        exam_code="199",
                        year=2026,
                        question_id=32,
                        type="subjective",
                        subject="writing",
                        title="199 联调卷·团队协作与个人担当",
                        stem="请围绕“团队协作与个人担当”写一篇论说文。",
                        analysis="重点看立意是否清楚、论证是否完整。",
                        point_ids=["199-WR-1-1"],
                        options=[],
                        answer="可围绕协作与担当相互支撑的关系展开。",
                        sub_questions=[{"id": 1, "stem": "完成一篇论说文。"}],
                        question_type="essay",
                        score=35,
                        grading_rubric={
                            "templateKey": "essay_rubric",
                            "templateVersion": "v1",
                            "version": "v2",
                            "status": "published",
                            "totalScore": 35,
                            "subQuestions": [
                                {
                                    "label": "审题立意",
                                    "prompt": "准确回应题意，观点明确。",
                                    "questionType": "reasoning",
                                    "maxScore": 10,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "观点明确",
                                            "maxScore": 10,
                                            "description": "中心论点清楚。"
                                        }
                                    ],
                                },
                                {
                                    "label": "结构组织",
                                    "prompt": "结构完整，层次清楚。",
                                    "questionType": "reasoning",
                                    "maxScore": 8,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "结构完整",
                                            "maxScore": 8,
                                            "description": "有开头、展开和结尾。"
                                        }
                                    ],
                                },
                                {
                                    "label": "论证内容",
                                    "prompt": "论据有效，分析到位。",
                                    "questionType": "reasoning",
                                    "maxScore": 10,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "论证展开",
                                            "maxScore": 10,
                                            "description": "论据和分析能够支撑观点。"
                                        }
                                    ],
                                },
                                {
                                    "label": "语言表达",
                                    "prompt": "语言通顺，表达规范。",
                                    "questionType": "reasoning",
                                    "maxScore": 7,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "表达规范",
                                            "maxScore": 7,
                                            "description": "语句通顺，文风稳定。"
                                        }
                                    ],
                                },
                            ],
                        },
                    ),
                ]
            )
            db.commit()

    def _register_and_get_auth_headers(self) -> dict[str, str]:
        payload = {
            "account": "exam_199_user",
            "password": "exam123456",
            "name": "199 测试用户",
        }
        response = self.client.post(f"{settings.api_v1_prefix}/auth/register", json=payload)
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def test_199_session_result_and_review_flow(self) -> None:
        headers = self._register_and_get_auth_headers()

        years_response = self.client.get(f"{settings.api_v1_prefix}/questions/years", params={"examCode": "199"})
        self.assertEqual(years_response.status_code, 200)
        self.assertEqual(years_response.json()["years"], [2026])

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"examCode": "199", "mode": "year_full", "year": 2026},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        create_payload = create_response.json()
        session_id = create_payload["session"]["id"]

        self.assertEqual(create_payload["session"]["examCode"], "199")
        self.assertEqual(create_payload["session"]["durationMinutes"], 180)
        self.assertEqual(len(create_payload["items"]), 10)
        self.assertEqual(sum(int(item["score"]) for item in create_payload["items"]), 200)
        self.assertEqual(
            [item["questionId"] for item in create_payload["items"]],
            [1, 2, 3, 4, 5, 6, 7, 8, 31, 32],
        )
        self.assertEqual(create_payload["items"][0]["sectionLabel"], "数学基础")
        self.assertEqual(create_payload["items"][4]["sectionLabel"], "逻辑推理")
        self.assertEqual(create_payload["items"][8]["questionType"], "essay")
        self.assertEqual(create_payload["items"][8]["sectionLabel"], "写作")

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit",
                params={"examCode": "199"},
                headers=headers,
            )
        self.assertEqual(submit_response.status_code, 200)

        with patch("app.services.subjective_grading_service.publish_exam_session_event", return_value=None):
            run_subjective_grading_for_session(session_id)

        result_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/result",
            params={"examCode": "199"},
            headers=headers,
        )
        self.assertEqual(result_response.status_code, 200)
        result_payload = result_response.json()
        self.assertTrue(result_payload["session"]["finalScoreReady"])
        self.assertEqual(result_payload["session"]["objectiveTotalScore"], 135)
        self.assertEqual(result_payload["session"]["subjectiveTotalScore"], 65)
        self.assertEqual(result_payload["session"]["finalTotalPossible"], 200)
        self.assertEqual(result_payload["session"]["finalTotalScore"], 0)
        self.assertEqual(result_payload["summary"]["subjectiveGradedCount"], 2)
        self.assertEqual(result_payload["summary"]["reviewableCount"], 10)
        self.assertEqual(
            [item["questionType"] for item in result_payload["subjectiveItems"]],
            ["essay", "essay"],
        )
        self.assertTrue(all(item["sectionLabel"] == "写作" for item in result_payload["subjectiveItems"]))

        review_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review?scope=reviewable",
            params={"examCode": "199"},
            headers=headers,
        )
        self.assertEqual(review_response.status_code, 200)
        review_payload = review_response.json()
        self.assertEqual(len(review_payload["items"]), 10)
        self.assertEqual(review_payload["items"][0]["examCode"], "199")
        self.assertEqual(review_payload["items"][0]["sectionLabel"], "数学基础")
        self.assertEqual(review_payload["items"][-1]["questionType"], "essay")
        self.assertEqual(review_payload["items"][-1]["sectionLabel"], "写作")


if __name__ == "__main__":
    unittest.main()
