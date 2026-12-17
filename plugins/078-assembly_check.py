#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Read-only consistency check of the product assembly record."""

import json

from loader import assembly, skus
from loader.plugin_helpers import result

PLUGIN = {
    'id': 'RP078',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'Assembly consistency',
    'version': '1.8',
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': False,
    'safety': 'query',
    'category': 'motor',
    'component': ['motor', 'bsp'],
    'batch': False,
    'timeout_s': 10,
    'documentation': {
        'title': '组装配置一致性',
        'criterion': '校验 product.json 的 components：IMU/BMS/末端执行器/相机/雷达/通信板/头部型号非空（NONE 表示未安装），'
                     '电机型号与总线数一致，自由度总和与总 dof、电机数一致，麦克风与其它传感器字段有效，SKU 非空；'
                     'IMU/电机/BMS/自由度/末端/相机/雷达/通信板/麦克风/其它传感器均可为 null（Orin NX 算力/交互形态）；'
                     '同时存在时才校验数量一致性；若 SKU 命中私有目录，components 必须与目录一致；不读取 /opt 的 robot.yaml；'
                     '结果只给组件名，不输出型号。',
    },
}


def probe():
    try:
        data = assembly.load()
    except ValueError as exc:
        return result('needs_review', str(exc))
    problems = assembly.validate(data) + skus.mismatch(data)
    details = assembly.summary(data)
    if problems:
        return result('fail', '; '.join(problems), details=details)
    return result('pass', 'assembly record is consistent', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
