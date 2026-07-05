from fastapi import FastAPI, status, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from enum import Enum
from datetime import date, datetime, timezone
from typing import Any

app = FastAPI(title="Co-working Space Desk Booking API")

# =====================================================================
# 📦 DỮ LIỆU MẪU (BỘ NHỚ TẠM TRÊN RAM)
# =====================================================================
desks = [
    {"id": 1, "desk_number": "DSK-A-01", "zone": "Zone A - Quiet Space",
        "price_per_day": 150000.0, "status": "AVAILABLE"},
    {"id": 2, "desk_number": "DSK-B-02", "zone": "Zone B - Creative",
        "price_per_day": 200000.0, "status": "AVAILABLE"},
    {"id": 3, "desk_number": "DSK-C-03", "zone": "Zone C - Panoramic",
        "price_per_day": 250000.0, "status": "MAINTENANCE"}
]

bookings = [
    {
        "id": 1,
        "desk_id": 1,
        "customer_name": "Nguyen Van A",
        "booking_date": "2026-07-01",
        "payment_status": "PAID"
    }
]

# =====================================================================
# 🛠️ SCHEMAS & ENUMS (PYDANTIC VALIDATION)
# =====================================================================


class StandardResponse(BaseModel):
    status_code: int
    message: str
    data: Any | None = None
    error: Any | None = None
    timestamp: str
    path: str


def create_success_response(req: Request, status_code: int, message: str, data: Any):
    current_time = datetime.now(timezone.utc).isoformat()
    return JSONResponse(
        status_code=status_code,
        content=StandardResponse(
            status_code=status_code,
            message=message,
            data=data,
            timestamp=current_time,
            path=req.url.path
        ).model_dump()
    )


def create_fail_response(req: Request, status_code: int, message: str, error: Any):
    current_time = datetime.now(timezone.utc).isoformat()
    return JSONResponse(
        status_code=status_code,
        content=StandardResponse(
            status_code=status_code,
            message=message,
            error=error,
            timestamp=current_time,
            path=req.url.path
        ).model_dump()
    )


class DeskStatusEnum(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    MAINTENANCE = "MAINTENANCE"


class PaymentStatusEnum(str, Enum):
    PENDING = "PENDING"
    PAID = "PAID"
    CANCELLED = "CANCELLED"


class DeskSchema(BaseModel):
    desk_number: str = Field(
        min_length=1, description="Mã số bàn làm việc duy nhất")
    zone: str = Field(min_length=1, description="Khu vực đặt bàn")
    price_per_day: float = Field(
        gt=0, description="Giá thuê theo ngày phải lớn hơn 0")
    status: DeskStatusEnum = Field(description="Trạng thái quy chuẩn của bàn")

    @field_validator("desk_number", "zone")
    @classmethod
    def valid_strip(cls, value: str, info) -> str:
        strip_value = value.strip()
        if not strip_value:
            raise ValueError(
                f"{info.field_name} không được để trống hoặc chỉ chứa khoảng trắng")
        return strip_value


class BookingSchema(BaseModel):
    desk_id: int = Field(gt=0, description="ID của bàn cần đặt")
    customer_name: str = Field(
        min_length=1, description="Tên khách hàng đặt chỗ")
    booking_date: date = Field(description="Ngày đăng ký sử dụng bàn")
    payment_status: PaymentStatusEnum = Field(
        description="Trạng thái thanh toán quy chuẩn")

    @field_validator("customer_name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        strip_value = value.strip()
        if not strip_value:
            raise ValueError("customer_name không được để trống")
        return strip_value

# =====================================================================
# 🛡️ GLOBAL EXCEPTION HANDLERS
# =====================================================================


@app.exception_handler(HTTPException)
def http_exception_handler(req: Request, exc: HTTPException):
    return create_fail_response(
        req=req, status_code=exc.status_code, message="Thất bại", error=exc.detail
    )


@app.exception_handler(Exception)
def exception_handler(req: Request, exc: Exception):
    return create_fail_response(
        req=req, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, message="Hệ thống gặp sự cố", error=str(exc)
    )

# =====================================================================
# 🚀 API PHÂN HỆ: QUẢN LÝ BÀN LÀM VIỆC (DESKS)
# =====================================================================


@app.get("/desks", tags=["QUẢN LÝ BÀN LÀM VIỆC"])
def get_all_desks(
    req: Request,
    zone_keyword: str | None = None,
    max_price: float | None = None,
    status: DeskStatusEnum | None = None
):
    results = list(desks)

    if zone_keyword:
        results = [d for d in results if zone_keyword.lower()
                   in d["zone"].lower()]

    if max_price is not None:
        results = [d for d in results if d["price_per_day"] <= max_price]

    if status:
        results = [d for d in results if d["status"] == status]

    return create_success_response(
        req=req, status_code=200, message="Lấy danh sách bàn làm việc thành công", data=results
    )


@app.get("/desks/{desk_id}", tags=["QUẢN LÝ BÀN LÀM VIỆC"])
def get_desk_detail(req: Request, desk_id: int):
    target = next((d for d in desks if d["id"] == desk_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Desk not found")

    return create_success_response(
        req=req, status_code=200, message="Lấy chi tiết bàn làm việc thành công", data=target
    )


@app.post("/desks", tags=["QUẢN LÝ BÀN LÀM VIỆC"], status_code=status.HTTP_201_CREATED)
def add_new_desk(req: Request, desk_req: DeskSchema):
    # Kiểm tra trùng desk_number toàn hệ thống
    is_duplicate = any(d["desk_number"].upper() ==
                       desk_req.desk_number.upper().strip() for d in desks)
    if is_duplicate:
        raise HTTPException(
            status_code=409, detail="Mã bàn desk_number này đã tồn tại trên hệ thống")

    new_desk = {
        "id": max((d["id"] for d in desks), default=0) + 1,
        "desk_number": desk_req.desk_number.upper().strip(),
        "zone": desk_req.zone.strip(),
        "price_per_day": desk_req.price_per_day,
        "status": desk_req.status.upper()
    }
    desks.append(new_desk)
    return create_success_response(
        req=req, status_code=201, message="Thêm bàn làm việc mới thành công", data=new_desk
    )


@app.put("/desks/{desk_id}", tags=["QUẢN LÝ BÀN LÀM VIỆC"])
def update_desk(req: Request, desk_id: int, desk_req: DeskSchema):
    target = next((d for d in desks if d["id"] == desk_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Desk not found")

    # Kiểm tra xem mã mới có trùng với bàn khác hay không
    is_duplicate = any(
        d["desk_number"].upper() == desk_req.desk_number.upper(
        ).strip() and d["id"] != desk_id
        for d in desks
    )
    if is_duplicate:
        raise HTTPException(
            status_code=409, detail="Mã số bàn desk_number bị trùng với vị trí khác")

    target.update(desk_req.model_dump(mode="json"))
    return create_success_response(
        req=req, status_code=200, message="Cập nhật thông tin bàn thành công", data=target
    )


@app.delete("/desks/{desk_id}", tags=["QUẢN LÝ BÀN LÀM VIỆC"], status_code=status.HTTP_204_NO_CONTENT)
def delete_desk(desk_id: int):
    target = next((d for d in desks if d["id"] == desk_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Desk not found")

    desks.remove(target)
    # 204 No Content yêu cầu trả về trực tiếp không kèm body response
    return None

# =====================================================================
# 🚀 API PHÂN HỆ: ĐẶT CHỖ VĂN PHÒNG (BOOKINGS)
# =====================================================================


@app.get("/bookings", tags=["ĐẶT CHỖ VĂN PHÒNG"])
def get_bookings_history(req: Request):
    return create_success_response(
        req=req, status_code=200, message="Lấy lịch sử đặt chỗ thành công", data=bookings
    )


@app.post("/bookings", tags=["ĐẶT CHỖ VĂN PHÒNG"], status_code=status.HTTP_201_CREATED)
def register_booking(req: Request, booking_req: BookingSchema):
    # 1. Kiểm tra sự tồn tại của bàn làm việc
    target_desk = next(
        (d for d in desks if d["id"] == booking_req.desk_id), None)
    if not target_desk:
        raise HTTPException(
            status_code=404, detail="Mã vị trí bàn desk_id không tồn tại trên hệ thống")

    # 2. Kiểm tra trạng thái bàn có đang AVAILABLE hay không
    if target_desk["status"] != "AVAILABLE":
        raise HTTPException(
            status_code=400,
            detail=f"Vị trí bàn hiện đang ở trạng thái {target_desk['status']}. Chỉ được đặt bàn khi trạng thái là AVAILABLE."
        )

    # 3. Biến đổi dữ liệu ngày nhập về chuỗi ISO để chuẩn hóa so sánh
    input_date_str = booking_req.booking_date.isoformat()

    # 4. Kiểm tra trùng lịch (Overbooking)
    is_overbooked = any(
        int(booking_req.desk_id) == int(
            b["desk_id"]) and input_date_str == b["booking_date"]
        for b in bookings
    )
    if is_overbooked:
        raise HTTPException(
            status_code=409,
            detail=f"Vị trí bàn số {target_desk['desk_number']} đã có khách đặt lịch vào ngày {input_date_str}!"
        )

    # Đăng ký thành công, sinh ID tự động max(id) + 1
    new_id = max((b["id"] for b in bookings), default=0) + 1
    new_booking = booking_req.model_dump(mode="json")
    new_booking["id"] = new_id

    bookings.append(new_booking)

    return create_success_response(
        req=req, status_code=201, message="Đăng ký giữ chỗ thành công", data=new_booking
    )
