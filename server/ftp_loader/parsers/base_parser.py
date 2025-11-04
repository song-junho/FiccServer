from abc import ABC, abstractmethod
from datetime import datetime

class BaseParser(ABC):
    @abstractmethod
    def parse(self, filename: str, lines: list[str]) -> list[dict]:
        """
        파일명과 라인 목록을 받아 MongoDB에 저장할 수 있는 dict 리스트로 변환
        """
        pass

    def extract_date_from_filename(self, filename: str) -> str:
        """
        파일명에서 'YYYYMMDD' 형식의 날짜 추출
        예: bond_rate_20250626.txt -> '2025-06-26'
        """
        try:
            date_str = filename.split('_')[-1].split('.')[0]
            return date_str #datetime.strptime(date_str, '%Y%m%d').date().isoformat()
        except Exception:
            return None