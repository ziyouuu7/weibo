#!/usr/bin/env python
# encoding: utf-8
import json
import os
import re
from scrapy import Spider, Request
from .common import parse_tweet_info, parse_long_tweet


class SuperTopicDirectSpider(Spider):
    """
    直接从超话界面采集帖子 (全量爬取)
    """
    name = "super_topic_direct_spider"
    base_url = "https://weibo.com"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.seen_tweet_ids = set()  # 用于去重

    def start_requests(self):
        """
        爬虫入口
        """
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
        super_topic_ids = {
            '赛博茶馆': '100808db7361122e6da5a3ca60cdeba1e5c92e',
            #'openclaw': '100808eff9e2cb7b0c8c77402128571629eeee',
        }

        for topic_name, container_id in super_topic_ids.items():
            # 需要遍历 pagebar: 0, 1, 2 三个子页
            for pagebar in [0, 1, 2]:
                url = (
                    f"https://weibo.com/p/aj/v6/mblog/mbloglist?"
                    f"ajwvr=6&domain=100808&page=1&pagebar={pagebar}&tab=super_index&pl_name=Pl_Core_MixedFeed__260"
                    f"&id={container_id}&script_uri=/p/{container_id}/super_index&feed_type=1"
                    f"&pre_page=1&domain_op=100808"
                )

                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
                    'Referer': f'https://weibo.com/p/{container_id}/super_index',
                    'Accept': '*/*',
                    'X-Requested-With': 'XMLHttpRequest'
                }

                yield Request(
                    url,
                    callback=self.parse,
                    headers=headers,
                    cookies=cookies,
                    meta={
                        'topic_name': topic_name,
                        'container_id': container_id,
                        'page': 1,
                        'pagebar': pagebar,
                        'current_page': 1,
                        'since_id': '',
                        'initial_cookies': cookies
                    }
                )

    def parse(self, response, **kwargs):
        """
        解析超话列表页
        """
        try:
            res_json = json.loads(response.text)
            code = res_json.get('code', '100000')
            msg = res_json.get('msg', '')

            # 微博接口返回 100000 表示成功
            if str(code) not in ['100000', '0']:
                self.logger.error(f"接口返回错误：Code {code}, Msg: {msg}, URL: {response.url}")
                return

            html = res_json.get('data', '')
            if isinstance(html, dict):
                html = ''

        except json.JSONDecodeError:
            self.logger.error(f"JSON 解析失败，返回内容：{response.text[:200]}")
            return

        if not html or '还没有内容' in html:
            self.logger.info(f'超话 "{response.meta["topic_name"]}" Page {response.meta["page"]} Pagebar {response.meta.get("pagebar", 0)} 已爬取完毕或无内容。')
            if response.meta['page'] == 1 and response.meta.get('pagebar', 0) == 0:
                self.logger.warning(
                    f"第一页返回空数据，请检查 Container ID 是否正确或 Cookie 是否有权限。返回数据：{res_json}")
            return

        # --- 提取微博 ID ---
        id_patterns = [
            r'weibo\.com/\d+/([^/?"]+)',
            r'mblogid[\'"]?:[\'"]([^\'"]+)',
            r'statuses/show\?id=([^&"\'>]+)'
        ]

        tweet_ids = []
        for pattern in id_patterns:
            ids = re.findall(pattern, html)
            if ids:
                tweet_ids.extend(ids)

        # --- 使用 Set 去重 ---
        tweet_ids = list(set(tweet_ids))

        # --- 过滤已见过的微博 ID ---
        new_tweet_ids = []
        for tid in tweet_ids:
            if tid not in self.seen_tweet_ids:
                new_tweet_ids.append(tid)
                self.seen_tweet_ids.add(tid)

        if not new_tweet_ids:
            self.logger.info(f'第 {response.meta["page"]} 页的 {len(tweet_ids)} 条微博全部已爬取过，跳过。')
        else:
            self.logger.info(f"第 {response.meta['page']} 页提取到 {len(new_tweet_ids)} 条新微博 (共 {len(tweet_ids)} 条，已去重过滤 {len(tweet_ids) - len(new_tweet_ids)} 条)，开始请求详情...")

        # --- 构造详情页请求（批量处理）---
        current_cookies = response.meta.get('initial_cookies', {})
        current_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
            'Referer': response.url
        }

        # 为每个微博 ID 构造请求
        for tweet_id in new_tweet_ids:
            url = f"https://weibo.com/ajax/statuses/show?id={tweet_id}"
            yield Request(
                url,
                callback=self.parse_tweet,
                headers=current_headers,
                cookies=current_cookies,
                meta=response.meta,
                priority=10,
                dont_filter=False  # 允许Scrapy自动去重
            )

        # --- 翻页逻辑 - 优化优先级策略 ---
        current_page = response.meta['page']
        next_page = current_page + 1
        pagebar = response.meta.get('pagebar', 0)
        container_id = response.meta['container_id']

        # 如果当前页有新数据，继续翻页
        if len(new_tweet_ids) > 0:
            next_url = (
                f"https://weibo.com/p/aj/v6/mblog/mbloglist?"
                f"ajwvr=6&domain=100808&page={next_page}&pagebar={pagebar}&tab=super_index&pl_name=Pl_Core_MixedFeed__260"
                f"&id={container_id}&script_uri=/p/{container_id}/super_index&feed_type=1"
                f"&pre_page={next_page}&domain_op=100808"
            )

            self.logger.info(f"准备请求第 {next_page} 页 (Pagebar={pagebar})...")

            yield Request(
                next_url,
                callback=self.parse,
                headers=current_headers,
                cookies=current_cookies,
                meta={
                    'topic_name': response.meta['topic_name'],
                    'container_id': container_id,
                    'page': next_page,
                    'pagebar': pagebar,
                    'initial_cookies': current_cookies
                },
                priority=0  # 提高翻页优先级，与详情页请求并行处理
            )
        else:
            self.logger.info(f'超话 "{response.meta["topic_name"]}" Pagebar {pagebar} 已全部爬取完毕，共爬取 {len(self.seen_tweet_ids)} 条微博。')

    def parse_tweet(self, response):
        """
        解析单条微博详情
        """
        try:
            data = json.loads(response.text)
        except json.JSONDecodeError:
            self.logger.warning(f"JSON 解析失败：{response.url}")
            return

        # 增加安全判断，防止 KeyError
        if not data:
            self.logger.warning(f"返回数据为空：{response.url}")
            return

        try:
            item = parse_tweet_info(data)

            # 如果解析失败（缺少必要字段），记录日志并跳过
            if item is None:
                self.logger.warning(f"微博数据不完整，跳过：{response.url}, 数据：{data}")
                return
            
            item['super_topic'] = response.meta['topic_name']

            # 处理长文本
            if item.get('isLongText'):
                url = "https://weibo.com/ajax/statuses/longtext?id=" + item['mblogid']

                current_cookies = response.meta.get('initial_cookies', {})
                current_headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    # 这里的 Referer 伪装成该微博的主页
                    'Referer': f"https://weibo.com/{item['user']['_id']}/{item['mblogid']}"
                }

                yield Request(
                    url,
                    callback=parse_long_tweet,
                    headers=current_headers,
                    cookies=current_cookies,
                    meta={'item': item},
                    priority=20,
                    # 关键：即使 403 也不要报错，直接忽略，保留原 item
                    errback=self.handle_longtext_error
                )
            else:
                yield item
        except KeyError as e:
            self.logger.warning(f"解析微博数据时缺少字段：{e}, 数据：{data}")
            # 跳过这条数据，避免爬虫崩溃
    
    def handle_longtext_error(self, failure):
        """
        处理长文本请求错误
        """
        self.logger.warning(f"长文本请求失败：{failure.request.url}, 错误：{failure.value}")
        # 返回原始 item，不丢失数据
        item = failure.request.meta['item']
        item['isLongText'] = False
        yield item

