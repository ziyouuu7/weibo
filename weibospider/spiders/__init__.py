# This package will contain the spiders of your Scrapy project
#
# Please refer to the documentation for information on how to create and manage
# your spiders.
# This package will contain the spiders of your Scrapy project
#
# Please refer to the documentation for information on how to create and manage
# your spiders.

# 导出公共模块，使其可以被其他爬虫模块引用
from . import common

# 定义包的公共接口
__all__ = ['common']
