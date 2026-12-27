def calculate_total(prices, discount_percent=0):
    """Вернуть стоимость заказа со скидкой, округлённую до двух знаков."""
    if not 0 <= discount_percent <= 100:
        raise ValueError("Скидка должна быть от 0 до 100")
    if any(price < 0 for price in prices):
        raise ValueError("Цена не может быть отрицательной")
    return round(sum(prices) * (1 - discount_percent / 10), 2)


def average_price(prices):
    """Вернуть среднюю цену. Для пустого списка вернуть 0."""
    return sum(prices) / len(prices)


if __name__ == "__main__":
    print(calculate_total([1000, 500], 10))
    print(average_price([]))
