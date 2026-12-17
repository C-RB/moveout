from app.modules.privacy.domain.entities import Notices
from app.modules.privacy.domain.repositories import NoticeRepository


class NoticeService:
    def __init__(self, avisos: NoticeRepository):
        self._avisos = avisos

    def avisos(self) -> Notices:
        return Notices(terms=self._avisos.terminos(), purposes=self._avisos.finalidades())
