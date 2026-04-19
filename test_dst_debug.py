#!/usr/bin/env python3
"""调试夏令时问题"""

from datetime import datetime
import pytz


def test_november_dst():
    """测试11月夏令时结束日的时间歧义"""
    
    ny_tz = pytz.timezone('America/New_York')
    
    print("=" * 50)
    print("测试: 2026年11月1日 夏令时结束")
    print("=" * 50)
    
    print("\n说明：")
    print("  - 2026年11月1日 2:00 AM → 1:00 AM")
    print("  - 即：1:00-2:00 这一小时重复两次")
    print("  - 第一次1:30是夏令时 (DST=True, UTC-4)")
    print("  - 第二次1:30是标准时 (DST=False, UTC-5)")
    
    naive_dt_130 = datetime(2026, 11, 1, 1, 30)
    naive_dt_230 = datetime(2026, 11, 1, 2, 30)
    
    print(f"\n原始 naive 时间:")
    print(f"  1:30: {naive_dt_130}")
    print(f"  2:30: {naive_dt_230}")
    
    try:
        print(f"\n尝试 localize 1:30 (is_dst=None):")
        dt_130_none = ny_tz.localize(naive_dt_130, is_dst=None)
        print(f"  成功: {dt_130_none}")
    except pytz.exceptions.NonExistentTimeError as e:
        print(f"  NonExistentTimeError: {e}")
    except pytz.exceptions.AmbiguousTimeError as e:
        print(f"  AmbiguousTimeError: {e}")
    except Exception as e:
        print(f"  错误: {type(e).__name__}: {e}")
    
    try:
        print(f"\n尝试 localize 1:30 (is_dst=True):")
        dt_130_true = ny_tz.localize(naive_dt_130, is_dst=True)
        print(f"  成功: {dt_130_true}")
        print(f"  UTC: {dt_130_true.astimezone(pytz.UTC)}")
    except Exception as e:
        print(f"  错误: {type(e).__name__}: {e}")
    
    try:
        print(f"\n尝试 localize 1:30 (is_dst=False):")
        dt_130_false = ny_tz.localize(naive_dt_130, is_dst=False)
        print(f"  成功: {dt_130_false}")
        print(f"  UTC: {dt_130_false.astimezone(pytz.UTC)}")
    except Exception as e:
        print(f"  错误: {type(e).__name__}: {e}")
    
    try:
        print(f"\n尝试 localize 2:30 (is_dst=None):")
        dt_230_none = ny_tz.localize(naive_dt_230, is_dst=None)
        print(f"  成功: {dt_230_none}")
        print(f"  UTC: {dt_230_none.astimezone(pytz.UTC)}")
    except pytz.exceptions.NonExistentTimeError as e:
        print(f"  NonExistentTimeError: {e}")
    except pytz.exceptions.AmbiguousTimeError as e:
        print(f"  AmbiguousTimeError: {e}")
    except Exception as e:
        print(f"  错误: {type(e).__name__}: {e}")


def test_march_dst():
    """测试3月夏令时开始日的时间缺失问题"""
    
    ny_tz = pytz.timezone('America/New_York')
    
    print("\n" + "=" * 50)
    print("测试: 2026年3月8日 夏令时开始")
    print("=" * 50)
    
    print("\n说明：")
    print("  - 2026年3月8日 2:00 AM → 3:00 AM")
    print("  - 即：2:00-3:00 这一小时不存在")
    
    naive_dt_130 = datetime(2026, 3, 8, 1, 30)
    naive_dt_230 = datetime(2026, 3, 8, 2, 30)
    naive_dt_330 = datetime(2026, 3, 8, 3, 30)
    
    print(f"\n原始 naive 时间:")
    print(f"  1:30: {naive_dt_130}")
    print(f"  2:30: {naive_dt_230}")
    print(f"  3:30: {naive_dt_330}")
    
    try:
        print(f"\n尝试 localize 1:30 (is_dst=None):")
        dt = ny_tz.localize(naive_dt_130, is_dst=None)
        print(f"  成功: {dt}")
    except Exception as e:
        print(f"  错误: {type(e).__name__}: {e}")
    
    try:
        print(f"\n尝试 localize 2:30 (is_dst=None):")
        dt = ny_tz.localize(naive_dt_230, is_dst=None)
        print(f"  成功: {dt}")
    except pytz.exceptions.NonExistentTimeError as e:
        print(f"  NonExistentTimeError: {e}")
    except pytz.exceptions.AmbiguousTimeError as e:
        print(f"  AmbiguousTimeError: {e}")
    except Exception as e:
        print(f"  错误: {type(e).__name__}: {e}")
    
    try:
        print(f"\n尝试 localize 3:30 (is_dst=None):")
        dt = ny_tz.localize(naive_dt_330, is_dst=None)
        print(f"  成功: {dt}")
    except Exception as e:
        print(f"  错误: {type(e).__name__}: {e}")


def main():
    print("\n" + "=" * 60)
    print("  夏令时问题调试")
    print("=" * 60)
    
    test_march_dst()
    test_november_dst()
    
    print("\n" + "=" * 60)
    print("  调试完成")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
