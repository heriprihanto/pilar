class AppError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        self.status = status
        self.code = code
        self.message = message
        self.details = details or []


def forbidden():
    raise AppError(403, "FORBIDDEN", "Anda tidak memiliki izin untuk tindakan ini.")


def not_found():
    raise AppError(404, "NOT_FOUND", "Data tidak ditemukan atau di luar wilayah akses.")
