def bond_price(face_value, coupon_rate, years_to_maturity, market_rate):
    # 연간 이자 지급액
    coupon_payment = face_value * coupon_rate
    # 현재 가치 계산
    present_value_coupons = sum(coupon_payment / (1 + market_rate) ** t for t in range(1, years_to_maturity + 1))
    present_value_face_value = face_value / (1 + market_rate) ** years_to_maturity
    # 채권 가격
    price = present_value_coupons + present_value_face_value
    return price

# 예시 사용
face_value = 100  # 채권의 액면가
coupon_rate = 0.002  # 연 이자율 (5%)
years_to_maturity = 10  # 만기까지의 연수
market_rate = 0.001  # 시장 이자율 (4%)

price = bond_price(face_value, coupon_rate, years_to_maturity, market_rate)
print(f"채권 가격: {price:.2f} 원")