from enum import Enum


class UserRole(str, Enum):
    SALESMAN = "salesman"
    ADMIN = "admin"
    PRODUCTION = "production"
    ACCOUNTANT = "accountant"
    OWNER = "owner"


class ItemType(str, Enum):
    RAW = "RAW"
    PACKAGING = "PACKAGING"
    FINISHED = "FINISHED"


class CustomerType(str, Enum):
    RETAILER = "RETAILER"
    DISTRIBUTOR = "DISTRIBUTOR"


class BomLineBasis(str, Enum):
    PER_BATCH = "PER_BATCH"
    PER_PACKET = "PER_PACKET"


class ProductionRunStatus(str, Enum):
    POSTED = "POSTED"


class CostType(str, Enum):
    LABOUR = "LABOUR"
    GAS_POWER = "GAS_POWER"
    OTHER = "OTHER"


class LedgerSourceType(str, Enum):
    PURCHASE = "PURCHASE"
    PRODUCTION_ISSUE = "PRODUCTION_ISSUE"
    PRODUCTION_OUTPUT = "PRODUCTION_OUTPUT"
    PRODUCTION_WASTE = "PRODUCTION_WASTE"
    DISPATCH = "DISPATCH"
    ADJUSTMENT = "ADJUSTMENT"
    CREDIT_NOTE = "CREDIT_NOTE"
    OPENING = "OPENING"


class OrderStatus(str, Enum):
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    PENDING_PRODUCTION = "PENDING_PRODUCTION"
    INVOICED = "INVOICED"
    DISPATCHED = "DISPATCHED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class InvoiceStatus(str, Enum):
    POSTED = "POSTED"
    DISPATCHED = "DISPATCHED"
    CANCELLED = "CANCELLED"


class SupplyType(str, Enum):
    INTRA_STATE = "INTRA_STATE"
    INTER_STATE = "INTER_STATE"


class PaymentMode(str, Enum):
    CASH = "CASH"
    UPI = "UPI"
    NEFT_RTGS = "NEFT_RTGS"
    CHEQUE = "CHEQUE"
    BANK_TRANSFER = "BANK_TRANSFER"
