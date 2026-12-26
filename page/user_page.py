import requests

from config import settings
from page.base_page import BasePage


class UserPage(BasePage):
    def get_profile(self):
        """查询当前登录用户信息，令牌失效时返回 401"""
        return self.api.send_request(path="/user/profile", method="GET")

    def expire_token(self):
        """调用运维接口让当前令牌失效，模拟登录态过期"""
        root = settings.BASE_URL.split("/api/v1")[0]
        return requests.post(f"{root}/__admin/expire_token", timeout=settings.TIMEOUT)
