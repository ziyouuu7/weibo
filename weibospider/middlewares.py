# encoding: utf-8


class IPProxyMiddleware(object):
    """
    代理IP中间件
    """

    @staticmethod
    def fetch_proxy():
        """
        获取一个代理IP
        """
        # 在这里配置你的代理IP，格式: "ip:port"
        # 示例：return "123.123.123.123:8080"
        # 如果有多个代理，可以随机返回其中一个
        proxy_list = [
            # 暂时不使用代理，先测试Cookie是否有效
            # 格式必须是 "ip:port"，例如：
            # "114.231.91.78:8080",
            # "456.456.456.456:8080",
        ]
        
        if proxy_list:
            import random
            return random.choice(proxy_list)
        return None

    def process_request(self, request, spider):
        """
        将代理IP添加到request请求中
        """
        proxy_data = self.fetch_proxy()
        if proxy_data:
            current_proxy = f'http://{proxy_data}'
            spider.logger.debug(f"current proxy:{current_proxy}")
            request.meta['proxy'] = current_proxy
