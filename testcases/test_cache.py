import os

import allure
import pytest

from common.json_util import get_value
from common.yaml_handler import YamlHandler
from page.cache_page import CachePage
from utils.assert_util import assert_msg_contain, assert_status_code
from utils.file_path import DATA_PATH

cache_data = YamlHandler(os.path.join(DATA_PATH, "cache_case.yaml")).read_yaml()
clear_cases = cache_data["clear_cache_cases"]
incognito_sequence = cache_data["incognito_sequence"]


@allure.feature("浏览器-缓存与无痕模式")
class TestCacheApi:

    @allure.story("清理各类缓存接口")
    @pytest.mark.parametrize("case", clear_cases, ids=lambda c: c["case_id"])
    def test_clear_cache(self, case):
        resp = CachePage().clear_cache(cache_type=case["cache_type"])
        res_json = resp.json()

        assert_status_code(resp)
        assert_msg_contain(res_json, case["expect_msg"])
        assert get_value(res_json, "data.cache_type") == case["cache_type"], "清理类型回显不符"

    @allure.story("非法缓存类型校验")
    def test_clear_cache_invalid_type(self):
        resp = CachePage().clear_cache(cache_type="video")
        res_json = resp.json()

        assert_status_code(resp)
        assert_msg_contain(res_json, "不支持的缓存类型")

    @allure.story("切换无痕模式开关")
    def test_switch_incognito(self):
        cache = CachePage()

        resp = cache.set_incognito_mode(status=True)
        res_json = resp.json()
        assert_status_code(resp)
        assert_msg_contain(res_json, "无痕模式已开启")
        assert get_value(res_json, "data.open") is True, "开关状态应为 True"

        resp_off = cache.set_incognito_mode(status=False)
        assert_msg_contain(resp_off.json(), "无痕模式已关闭")
        assert get_value(resp_off.json(), "data.open") is False, "开关状态应为 False"

    @allure.story("无痕模式连续开关")
    def test_incognito_switch_sequence(self):
        """开启 → 关闭 → 再开启，每步响应里的开关值与提示都跟随入参"""
        cache = CachePage()

        for step in incognito_sequence:
            resp = cache.set_incognito_mode(status=step["open"])
            res_json = resp.json()

            assert_status_code(resp)
            assert_msg_contain(res_json, step["expect_msg"])
            assert get_value(res_json, "data.open") is step["open"], "开关值应与入参一致"

    @allure.story("图片与 Cookie 缓存分别清理")
    def test_clear_cache_types_independent(self):
        """先只清图片缓存、再只清 Cookie，两类清理次数各自累加，互不影响"""
        cache = CachePage()

        before = get_value(cache.cache_status().json(), "data.cache") or {}
        before_image = before.get("image", 0)
        before_cookie = before.get("cookie", 0)

        image_res = cache.clear_cache(cache_type="image")
        image_json = image_res.json()
        after_image = get_value(cache.cache_status().json(), "data.cache")

        assert_status_code(image_res)
        assert_msg_contain(image_json, "缓存清理完成")
        assert after_image.get("image") == before_image + 1, "图片缓存清理次数应递增 1"
        assert after_image.get("cookie", 0) == before_cookie, "清理图片缓存不应改动 Cookie 计数"

        cookie_res = cache.clear_cache(cache_type="cookie")
        cookie_json = cookie_res.json()
        after_cookie = get_value(cache.cache_status().json(), "data.cache")

        assert_status_code(cookie_res)
        assert_msg_contain(cookie_json, "缓存清理完成")
        assert after_cookie.get("cookie") == before_cookie + 1, "Cookie 缓存清理次数应递增 1"
        assert after_cookie.get("image") == before_image + 1, "图片缓存计数应保持不变"
