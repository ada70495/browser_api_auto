import allure
import pytest
import os
from page.login_page import LoginPage
from page.user_page import UserPage
from config import settings
from utils.assert_util import assert_status_code, assert_msg_contain, assert_json_contain
from utils.file_path import DATA_PATH
from common.yaml_handler import YamlHandler

yaml_path = os.path.join(DATA_PATH, "login_case.yaml")
login_data = YamlHandler(yaml_path).read_yaml()["login_cases"]

@allure.feature("浏览器-登录模块")
class TestLoginApi:
    @allure.story("账号密码登录接口")
    @pytest.mark.parametrize("case", login_data)
    def test_login_api(self, case):
        """yaml数据驱动执行多场景登录用例"""
        login = LoginPage()
        resp = login.login(username=case["username"], password=case["password"])
        res_json = resp.json()

        # 基础状态码断言
        assert_status_code(resp, case["expect_code"])
        # 提示文案断言
        assert_msg_contain(res_json, case["expect_msg"])
        # 成功用例额外校验token存在
        if case.get("expect_token_exist"):
            assert_json_contain(res_json["data"], "token")

    @allure.story("令牌失效后重新登录")
    def test_login_token_expired_relogin(self):
        """令牌失效后带旧令牌访问返回 401，重新登录拿到新令牌后可继续访问"""
        user = UserPage()
        before = user.get_profile()
        assert_status_code(before)
        assert_json_contain(before.json()["data"], "username")

        old_token = settings.get_token()
        user.expire_token()

        expired = user.get_profile()
        assert_status_code(expired, 401)
        assert_msg_contain(expired.json(), "登录已失效")

        relogin = LoginPage().login(settings.TEST_USER, settings.TEST_PWD)
        relogin_json = relogin.json()
        assert_status_code(relogin)
        new_token = relogin_json["data"]["token"]
        assert new_token != old_token, "重新登录应签发新令牌"
        settings.set_token(new_token)

        after = user.get_profile()
        assert_status_code(after)
        assert_json_contain(after.json()["data"], "role")