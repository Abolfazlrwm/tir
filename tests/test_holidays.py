import datetime
import unittest

import helpers
from tir import holidays, jalali, timeir

# The titles of the official holidays of 1405 on time.ir.
TITLES = {
    "جشن نوروز/جشن سال نو": "Nowruz",
    "عیدنوروز": "Nowruz",
    "عید سعید فطر": "Eid al-Fitr",
    "تعطیل به مناسبت عید سعید فطر": "Eid al-Fitr holiday",
    "روز جمهوری اسلامی": "Islamic Republic Day",
    "جشن سیزده به در": "Sizdah Bedar",
    "شهادت امام جعفر صادق (ع)": "Martyrdom of Imam Sadiq",
    "عید سعید قربان": "Eid al-Adha",
    "رحلت حضرت امام خمینی": "Demise of Imam Khomeini",
    "عید سعید غدیر خم": "Eid al-Ghadir",
    "قیام 15 خرداد": "15 Khordad Uprising",
    "تاسوعای حسینی": "Tasua",
    "عاشورای حسینی": "Ashura",
    "اربعین حسینی": "Arbaeen",
    "رحلت رسول اکرم؛شهادت امام حسن مجتبی (ع)": "Demise of the Prophet and Imam Hasan",
    "شهادت امام رضا (ع)": "Martyrdom of Imam Reza",
    "شهادت امام حسن عسکری (ع)": "Martyrdom of Imam Hasan Askari",
    "میلاد رسول اکرم و امام جعفر صادق (ع)": "Birth of the Prophet",
    "شهادت حضرت فاطمه زهرا (س)": "Martyrdom of Fatimah",
    "ولادت امام علی (ع) و روز پدر": "Birth of Imam Ali",
    "مبعث رسول اکرم (ص)": "Mab'ath",
    "ولادت حضرت قائم عجل الله تعالی فرجه و جشن نیمه شعبان": "Birth of Imam Mahdi",
    "پیروزی انقلاب اسلامی": "Revolution Day",
    "شهادت حضرت علی (ع)": "Martyrdom of Imam Ali",
    "روز ملی شدن صنعت نفت ایران": "Oil Nationalization Day",
}


class EnglishNameTest(unittest.TestCase):
    def test_official_holidays_of_time_ir(self):
        for title, name in TITLES.items():
            with self.subTest(title=title):
                self.assertEqual(holidays.english_name(title), name)

    def test_offline_titles(self):
        for title in jalali.FIXED_HOLIDAYS.values():
            self.assertIsNotNone(holidays.english_name(title), title)

    def test_labels(self):
        holiday = holidays.Holiday(1405, 1, 1, ["جشن نوروز/جشن سال نو", "عید سعید فطر"])
        self.assertEqual(holiday.label(), "Nowruz / Eid al-Fitr")
        self.assertEqual(holiday.label(persian=True), "جشن نوروز/جشن سال نو / عید سعید فطر")
        self.assertEqual(
            holidays.Holiday(1405, 12, 9, ["شهادت حضرت علی (ع)", "عنوانی دیگر"]).label(), "Martyrdom of Imam Ali (+1)"
        )
        self.assertEqual(holidays.Holiday(1405, 5, 5, ["عنوانی دیگر"]).label(), "عنوانی دیگر")
        self.assertEqual(holidays.Holiday(1405, 10, 16).date, datetime.date(2027, 1, 6))


class HolidayListTest(unittest.TestCase):
    def test_official_holidays(self):
        year = timeir.parse_year_page(helpers.year_page())
        found = holidays.official_holidays(year)
        self.assertEqual([(holiday.month, holiday.day) for holiday in found], sorted(helpers.HOLIDAYS))
        self.assertEqual(found[3].titles, ["مبعث رسول اکرم (ص)"])

    def test_next_holiday(self):
        year = timeir.parse_year_page(helpers.year_page())
        holiday = holidays.next_holiday(year, helpers.TODAY)
        self.assertEqual((holiday.month, holiday.day, holiday.label()), (10, 16, "Mab'ath"))

    def test_next_holiday_is_in_the_next_year(self):
        year = jalali.year_calendar(1405)
        holiday = holidays.next_holiday(year, datetime.date(2027, 3, 20))  # 29 Esfand 1405
        self.assertEqual((holiday.year, holiday.month, holiday.day), (1406, 1, 1))


if __name__ == "__main__":
    unittest.main()
