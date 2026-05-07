import enum


class Role(str, enum.Enum):
    USUARIO = "usuario"
    TALLER = "taller"
    TIENDA = "tienda"
    ADMIN = "admin"


class UserStatus(str, enum.Enum):
    PENDING_VERIFICATION = "pending_verification"
    PENDING = "pending"
    ACTIVE = "active"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class ApprovalStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Combustible(str, enum.Enum):
    NAFTA = "nafta"
    DIESEL = "diesel"
    GNC = "gnc"
    ELECTRICO = "electrico"
    HIBRIDO = "hibrido"


class Transmision(str, enum.Enum):
    MANUAL = "manual"
    AUTOMATICA = "automatica"


class Urgencia(str, enum.Enum):
    BAJA = "baja"
    MEDIA = "media"
    ALTA = "alta"


class QRStatus(str, enum.Enum):
    DRAFT = "draft"
    ABIERTA = "abierta"
    CERRADA = "cerrada"
    CANCELADA = "cancelada"
    CERRADA_POR_EXPIRACION = "cerrada_por_expiracion"


class QuoteStatus(str, enum.Enum):
    ENVIADA = "enviada"
    SELECCIONADA = "seleccionada"
    RECHAZADA = "rechazada"
    EXPIRADA = "expirada"
    RETIRADA = "retirada"


class OrderStatus(str, enum.Enum):
    CREADA = "creada"
    PAGADA = "pagada"
    FALLIDA = "fallida"
    CANCELADA = "cancelada"
    REEMBOLSADA = "reembolsada"


class ServiceStatus(str, enum.Enum):
    PENDIENTE = "pendiente"
    EN_PROCESO = "en_proceso"
    FINALIZADO = "finalizado"


class ItemType(str, enum.Enum):
    SERVICE = "service"
    PART = "part"


class EmailStatus(str, enum.Enum):
    SENT = "sent"
    FAILED = "failed"
    SKIPPED = "skipped"
