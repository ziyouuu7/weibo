#!/usr/bin/env python
# encoding: utf-8
"""
Author: nghuyong
Mail: nghuyong@163.com
Created Time: 2020/4/14
"""
import json
import os
import time
from scrapy import Spider
from scrapy.http import Request
from spiders.comment import parse_user_info


class FollowerSpider(Spider):
    """
    微博关注数据采集
    """
    name = "follower"
    base_url = 'https://weibo.com/ajax/friendships/friends'

    def start_requests(self):
        """
        爬虫入口
        """
        # 读取 Cookie
        cookie_file = os.path.join(os.path.dirname(__file__), '..', 'cookie.txt')
        cookies = {}
        try:
            with open(cookie_file, 'r', encoding='utf-8') as f:
                cookie_str = f.read().strip()
                if not cookie_str:
                    self.logger.error("cookie.txt 文件为空！")
                    return
    
                for item in cookie_str.split(';'):
                    item = item.strip()
                    if '=' in item:
                        key, value = item.split('=', 1)
                        cookies[key.strip()] = value.strip()
    
        except Exception as e:
            self.logger.error(f"读取 Cookie 失败：{e}")
            return
            
        # 这里 user_ids 可替换成实际待采集的数据
        # 从 JSONL 文件中提取的用户 IDs（与 user_spider 保持一致）
        user_ids = [
            '1029527725', '1043848755', '1045158427', '1065928502', '1111681197', '1131243211', '1150169277', '1198290983', '1218802907', '1224161485',
            '1225855923', '1232295732', '1236805781', '1286170170', '1310726543', '1337043211', '1346563572', '1376085914', '1400122004', '1401081891',
            '1403985862', '1404376560', '1404601320', '1415593281', '1448635335', '1450211700', '1516613321', '1516635112', '1549063143', '1589323770',
            '1609036285', '1614572734', '1615832477', '1617764514', '1636513812', '1639733600', '1641594055', '1642754484', '1647459472', '1654587333',
            '1655656642', '1658255362', '1692033665', '1700894884', '1710195550', '1717033402', '1720133105', '1727750107', '1744122475', '1748642283',
            '1748870755', '1749226392', '1757693803', '1762253415', '1764303661', '1773906717', '1783943547', '1806159994', '1807130047', '1822723812',
            '1842347007', '1878437463', '1930601384', '1965744033', '1975526871', '1992788181', '2002020501', '2041266127', '2046181133', '2062719533',
            '2102082750', '2153995793', '2173670092', '2187813257', '2192828333', '2281454430', '2285783634', '2348443757', '2363712215', '2368283623',
            '2370627490', '2423246144', '2513301754', '2607242781', '2631720635', '2707419921', '2714959203', '2727330967', '2749353361', '2772605031',
            '2798467624', '2806505661', '2859057205', '2988345543', '3106213763', '3204313415', '3206390893', '3214176141', '3219174410', '3267841245',
            '3368951510', '3478956583', '3478957543', '3556671005', '3697273467', '3851959776', '4056959192', '4058700152', '4069279954', '5048040661',
            '5078115336', '5103612386', '5178123123', '5201054368', '5205967610', '5257562511', '5310479006', '5325704396', '5339105727', '5400763872',
            '5443304912', '5453255787', '5476257127', '5491681746', '5508267228', '5516678149', '5527166542', '5529681898', '5533988890', '5595226086',
            '5616016374', '5679432819', '5687328111', '5706114597', '5762999670', '5763747167', '5777227559', '5811107415', '5819217004', '5847203283',
            '5856749806', '5886512704', '6006281068', '6034296138', '6052417087', '6093648245', '6122315512', '6134873388', '6166818022', '6210960160',
            '6339382141', '6401700845', '6450294348', '6501975797', '6516579468', '6650350362', '6668784292', '6740448932', '6780429145', '6808810981',
            '6817634738', '6854591210', '7033036853', '7212176192', '7310781808', '7333954582', '7372215390', '7376221289', '7402396589', '7425940663',
            '7460362307', '7487878685', '7516438841', '7554673078', '7747496056', '7755929899', '7812244321', '7826781507', '7836643278', '7848998406',
            '7883440461', '7905315703', '7920321993', '7923528102', '7925920292', '7934090034', '7981149173', '7981690143', '7989600792', '8206837392',
            '8234800348', '8339926801', '8346031783', '8387496134', '8388737191'
        ]
            
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
            'Referer': 'https://weibo.com/',
            'Accept': '*/*',
            'X-Requested-With': 'XMLHttpRequest'
        }
            
        for user_id in user_ids:
            url = self.base_url + f"?page=1&uid={user_id}"
            yield Request(url, callback=self.parse, meta={'user': user_id, 'page_num': 1}, headers=headers, cookies=cookies, errback=self.handle_error)

    def parse(self, response, **kwargs):
        """
        网页解析
        """
        # 检查是否是 403 错误
        if response.status == 403:
            self.logger.error(f'403 Forbidden for {response.url}')
            self.logger.error(f'Response body: {response.text[:1000]}')
            # 记录 403 错误的 URL 和用户 ID
            with open('failed_403_follower_urls.txt', 'a', encoding='utf-8') as f:
                f.write(f'{response.url}\n')
            # 遇到 403 时暂停更长时间
            self.logger.info('遇到 403 错误，暂停 60 秒...')
            time.sleep(60)
            return
        
        try:
            data = json.loads(response.text)
            if not data.get('users'):
                self.logger.warning(f'No users field in response for {response.url}')
                return
            
            for user in data['users']:
                item = dict()
                item['fan_id'] = response.meta['user']
                item['follower_info'] = parse_user_info(user)
                item['_id'] = response.meta['user'] + '_' + item['follower_info']['_id']
                yield item
            
            if data['users']:
                response.meta['page_num'] += 1
                url = self.base_url + f"?page={response.meta['page_num']}&uid={response.meta['user']}"
                # 每页之间增加额外延迟
                self.logger.info(f'采集第{response.meta["page_num"]}页，等待 5 秒...')
                time.sleep(5)
                yield Request(url, callback=self.parse, meta=response.meta, errback=self.handle_error)
        except (KeyError, json.JSONDecodeError) as e:
            self.logger.error(f'Error parsing response from {response.url}: {e}')
            self.logger.error(f'Response text: {response.text[:500]}')
    
    def handle_error(self, failure):
        """
        处理请求错误（网络错误、连接拒绝等）
        """
        self.logger.error(f'Request failed: {failure.request.url}')
        self.logger.error(f'Error type: {type(failure.value).__name__}')
        self.logger.error(f'Error message: {failure.value}')
        # 记录失败的 URL，可以稍后重试
        with open('failed_follower_urls.txt', 'a', encoding='utf-8') as f:
            f.write(f'{failure.request.url}\n')
