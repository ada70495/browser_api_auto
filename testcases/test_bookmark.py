import os

import allure
import pytest

from common.json_util import get_value
from common.yaml_handler import YamlHandler
from page.bookmark_page import BookmarkPage
from utils.assert_util import assert_json_contain, assert_msg_contain, assert_status_code
from utils.file_path import DATA_PATH

bookmark_cfg = YamlHandler(os.path.join(DATA_PATH, "bookmark_case.yaml")).read_yaml()
bookmark_data = bookmark_cfg["add_bookmark_cases"]
search_cfg = bookmark_cfg["search_by_url"]


@allure.feature("浏览器-收藏夹模块")
class TestBookmarkApi:

    @allure.story("新增收藏接口")
    @pytest.mark.parametrize("case", bookmark_data, ids=lambda c: c["case_id"])
    def test_add_bookmark(self, case):
        resp = BookmarkPage().add_bookmark(title=case["title_name"], url=case["url"])
        res_json = resp.json()

        assert_status_code(resp)
        assert_msg_contain(res_json, case["expect_msg"])
        if case["expect_msg"] == "收藏添加成功":
            assert_json_contain(res_json["data"], "bookmark_id")
            assert get_value(res_json, "data.url") == case["url"], "返回链接应与入参一致"

    @allure.story("获取收藏列表接口")
    def test_get_bookmark_list(self):
        resp = BookmarkPage().get_bookmark_list()
        res_json = resp.json()

        assert_status_code(resp)
        assert_msg_contain(res_json, "查询成功")
        assert get_value(res_json, "data.total") >= 1, "至少应有一条收藏记录"
        assert isinstance(get_value(res_json, "data.list"), list), "list 字段应为数组"
        assert get_value(res_json, "data.total") == len(get_value(res_json, "data.list")), (
            "total 应与列表长度一致"
        )

    @allure.story("按关键字搜索收藏")
    def test_search_bookmark(self):
        bookmark = BookmarkPage()
        created = bookmark.add_bookmark("关键字搜索", "https://www.python.org").json()
        assert created.get("code") == 200, "前置新增收藏失败"

        resp = bookmark.get_bookmark_list(keyword="python")
        res_json = resp.json()

        assert_status_code(resp)
        assert_msg_contain(res_json, "查询成功")
        assert get_value(res_json, "data.total") >= 1, "按关键字应能搜到收藏"
        for item in get_value(res_json, "data.list"):
            assert "python" in item["url"] or "python" in item["title"], "搜索结果应命中关键字"

    @allure.story("删除收藏接口")
    def test_delete_bookmark(self):
        bookmark = BookmarkPage()

        created = bookmark.add_bookmark("待删除", "https://www.example.com").json()
        bookmark_id = get_value(created, "data.bookmark_id")
        assert bookmark_id is not None, "前置新增收藏失败"

        resp = bookmark.delete_bookmark(bookmark_id)
        res_json = resp.json()
        assert_status_code(resp)
        assert_msg_contain(res_json, "收藏删除成功")

        # 再删一次，验证删除操作的幂等性
        again = bookmark.delete_bookmark(bookmark_id).json()
        assert_msg_contain(again, "收藏不存在")

        remain = bookmark.get_bookmark_list().json()
        ids = [item["bookmark_id"] for item in get_value(remain, "data.list")]
        assert bookmark_id not in ids, "删除后列表中不应再有该收藏"

    @allure.story("收藏标题含特殊字符")
    def test_add_bookmark_special_title(self):
        """标题含 & < > 与引号时原样保存，且能按字符片段检索到"""
        bookmark = BookmarkPage()
        title = '特殊字符&A <标签> "引号"'
        url = "https://www.example.com/special?a=1&b=2"

        resp = bookmark.add_bookmark(title, url)
        res_json = resp.json()

        assert_status_code(resp)
        assert_msg_contain(res_json, "收藏添加成功")
        assert get_value(res_json, "data.title") == title, "标题应原样保存，特殊字符不被转义"
        assert get_value(res_json, "data.url") == url, "带参数的链接应原样保存"

        found = bookmark.get_bookmark_list(keyword="特殊字符&A").json()
        hit = [i for i in get_value(found, "data.list") if i["bookmark_id"] == get_value(res_json, "data.bookmark_id")]
        assert hit, "按特殊字符片段应能检索到该收藏"
        assert hit[0]["title"] == title, "检索结果标题与新增时一致"

    @allure.story("关键字命中链接而非标题")
    def test_search_bookmark_by_url(self):
        """标题里不含关键字、只有链接包含时也要能搜到，说明匹配范围覆盖 url"""
        bookmark = BookmarkPage()
        created = bookmark.add_bookmark(search_cfg["title"], search_cfg["url"]).json()
        assert created.get("code") == 200, "前置新增收藏失败"
        bookmark_id = created["data"]["bookmark_id"]

        found = bookmark.get_bookmark_list(keyword=search_cfg["keyword"]).json()
        hits = [i for i in get_value(found, "data.list") if i["bookmark_id"] == bookmark_id]

        assert hits, "链接含关键字时也应命中"
        assert search_cfg["keyword"] not in hits[0]["title"], "标题本身不含该关键字"
        assert search_cfg["keyword"] in hits[0]["url"], "命中来源是链接"

    @allure.story("删除收藏后总数递减")
    def test_bookmark_total_after_delete(self):
        """新增两条后 total 加 2；删掉其中一条后 total 减 1，与列表长度同步"""
        bookmark = BookmarkPage()
        before = get_value(bookmark.get_bookmark_list().json(), "data.total")

        ids = []
        for index in range(2):
            created = bookmark.add_bookmark(
                f"总数校验{index}", f"https://www.example.com/total/{index}"
            ).json()
            assert created.get("code") == 200, "前置新增收藏失败"
            ids.append(created["data"]["bookmark_id"])

        added = bookmark.get_bookmark_list().json()["data"]
        assert added["total"] == before + 2, "新增两条后 total 加 2"
        assert added["total"] == len(added["list"]), "total 与列表长度一致"

        bookmark.delete_bookmark(ids[0]).json()
        after = bookmark.get_bookmark_list().json()["data"]
        remain_ids = [i["bookmark_id"] for i in after["list"]]

        assert after["total"] == added["total"] - 1, "删除一条后 total 减 1"
        assert after["total"] == len(after["list"]), "删除后 total 与列表长度仍一致"
        assert ids[0] not in remain_ids, "被删收藏不在列表中"
        assert ids[1] in remain_ids, "另一条收藏仍在列表中"

    @allure.story("关键字无命中时返回空列表")
    def test_search_bookmark_no_match(self):
        bookmark = BookmarkPage()
        bookmark.add_bookmark("无命中对照", "https://www.example.com").json()

        resp = bookmark.get_bookmark_list(keyword="no_such_keyword_9f2c")
        res_json = resp.json()

        assert_status_code(resp)
        assert_msg_contain(res_json, "查询成功")
        assert get_value(res_json, "data.total") == 0, "无命中时总数应为 0"
        assert get_value(res_json, "data.list") == [], "无命中时列表应为空数组"
