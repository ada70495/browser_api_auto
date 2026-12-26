import os

import allure
import pytest

from common.json_util import get_value
from common.yaml_handler import YamlHandler
from page.history_page import HistoryPage
from utils.assert_util import assert_msg_contain, assert_status_code
from utils.file_path import DATA_PATH

history_yaml_path = os.path.join(DATA_PATH, "history_case.yaml")
history_data = YamlHandler(history_yaml_path).read_yaml()["add_history_cases"]


@allure.feature("浏览器-浏览历史模块")
class TestHistoryApi:
    @allure.story("新增浏览记录接口")
    @pytest.mark.parametrize("case", history_data, ids=lambda c: c["case_id"])
    def test_add_history(self, case):
        history = HistoryPage()
        resp = history.add_history(
            title=case["title_name"], url=case["url"], visit_time=case["visit_time"]
        )
        res_json = resp.json()
        assert_status_code(resp)
        assert_msg_contain(res_json, case["expect_msg"])

    @allure.story("查询浏览历史列表")
    def test_get_history_list(self):
        history = HistoryPage()
        history.add_history("列表查询前置", "https://www.example.com", "2026-07-22 12:00:00")

        resp = history.get_history_list()
        res_json = resp.json()

        assert_status_code(resp)
        assert_msg_contain(res_json, "查询成功")
        assert get_value(res_json, "data.total") >= 1, "至少应有一条历史记录"
        assert get_value(res_json, "data.total") == len(get_value(res_json, "data.list")), (
            "total 应与列表长度一致"
        )

    @allure.story("一键清空全部历史记录")
    def test_clear_history(self):
        history = HistoryPage()
        history.add_history("待清空记录", "https://www.example.com", "2026-07-22 12:00:00")

        resp = history.clear_all_history()
        res_json = resp.json()

        assert_status_code(resp)
        assert_msg_contain(res_json, "历史记录已清空")
        assert get_value(res_json, "data.cleared") >= 1, "清空条数应大于 0"

        # 清空后再次查询，列表应为空
        after = history.get_history_list().json()
        assert get_value(after, "data.total") == 0, "清空后历史记录总数应为 0"

    @allure.story("清空后重新开始计数")
    def test_history_add_after_clear(self):
        """清空把总数归零，之后再新增从 1 条重新累计，不残留清空前的记录"""
        history = HistoryPage()
        history.add_history("清空前一", "https://www.example.com/before-1", "2026-12-26 09:00:00")
        history.add_history("清空前二", "https://www.example.com/before-2", "2026-12-26 09:10:00")

        assert_status_code(history.clear_all_history())
        assert get_value(history.get_history_list().json(), "data.total") == 0, "清空后总数应为 0"

        assert_status_code(
            history.add_history(
                "清空后新记录", "https://www.example.com/after-clear", "2026-12-26 10:00:00"
            )
        )
        res_json = history.get_history_list().json()
        titles = [item["title"] for item in get_value(res_json, "data.list")]

        assert_status_code(history.get_history_list())
        assert get_value(res_json, "data.total") == 1, "清空后新增应重新从 1 条累计"
        assert titles == ["清空后新记录"], "列表只应保留清空后新增的那条"

    @allure.story("多条记录按访问时间追加")
    def test_history_records_order(self):
        history = HistoryPage()
        before_total = get_value(history.get_history_list().json(), "data.total")

        records = [
            ("顺序校验一", "https://www.example.com/a", "2026-11-21 09:00:00"),
            ("顺序校验二", "https://www.example.com/b", "2026-11-21 10:00:00"),
            ("顺序校验三", "https://www.example.com/c", "2026-11-21 11:00:00"),
        ]
        for title, url, visit_time in records:
            assert_status_code(history.add_history(title, url, visit_time))

        res_json = history.get_history_list().json()
        assert_status_code(history.get_history_list())
        assert get_value(res_json, "data.total") == before_total + len(records), "总数应按新增条数递增"

        tail = [item["title"] for item in get_value(res_json, "data.list")][-len(records):]
        assert tail == [r[0] for r in records], "列表尾部顺序应与添加顺序一致"

    @allure.story("跨天记录按追加顺序排列")
    def test_history_cross_day_order(self):
        """前一天深夜、次日凌晨与次日傍晚的三条记录，按追加顺序排在列表尾部"""
        history = HistoryPage()
        before_total = get_value(history.get_history_list().json(), "data.total")

        records = [
            ("跨天前一晚", "https://www.example.com/day1", "2026-11-27 23:50:00"),
            ("跨天次日凌晨", "https://www.example.com/day2-am", "2026-11-28 00:10:00"),
            ("跨天次日傍晚", "https://www.example.com/day2-pm", "2026-11-28 18:30:00"),
        ]
        for title, url, visit_time in records:
            assert_status_code(history.add_history(title, url, visit_time))

        res_json = history.get_history_list().json()
        assert get_value(res_json, "data.total") == before_total + len(records), (
            "跨天追加后总数应按条数递增"
        )
        tail = [item["title"] for item in get_value(res_json, "data.list")][-len(records):]
        assert tail == [r[0] for r in records], "跨天记录的尾部顺序仍应与追加顺序一致"
