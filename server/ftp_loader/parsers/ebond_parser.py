from .base_parser import BaseParser

class EBondParser(BaseParser):
    def parse(self, filename: str, lines: list[str]) -> list[dict]:
        date = self.extract_date_from_filename(filename)
        results = []
        for line in lines:
            if not line.strip(): continue
            try:
                results.append({
                    'date': line[0:8],
                    'bond_code': line[8:20],
                    'bond_name': line[26:26+33],
                    'ytm': float(line[71:86]),
                    'clean_price': float(line[86:96]),
                    'duration': float(line[96:102]),
                    'convexity': float(line[103:110])
                })
            except Exception as e:
                print(f"[WARN] bond_parser parsing error: {e} in line -> {line}")
        return results