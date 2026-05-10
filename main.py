from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import pandas as pd
import io

app = FastAPI(title="MFM Integration API")

# Configure CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class GenerateRequest(BaseModel):
    data_type: int
    indication_type: int
    modbus_base_address: int
    total_no_of_signal: int
    first_object_address: int

class CalculateModbusRequest(BaseModel):
    first_object_address: int
    modbus_base_address: int
    block_address: int
    object_bit_address: int

@app.post("/api/generate")
async def generate_excel(request: GenerateRequest):
    # Validation
    if request.modbus_base_address < 1 or request.modbus_base_address > 9999:
        raise HTTPException(status_code=400, detail="Modbus base address must be between 1 and 9999")
        
    if request.data_type != 1 or request.indication_type != 1:
        raise HTTPException(status_code=400, detail="Currently only Binary (1) and Single Indication (1) are fully supported.")
        
    if request.total_no_of_signal > 480:
         raise HTTPException(status_code=400, detail="Total number of signals exceeds limit (480) for single binary topic.")

    quotient = request.total_no_of_signal // 16
    total_object = quotient + 1 if request.total_no_of_signal % 16 != 0 else quotient
    if request.total_no_of_signal == 0: total_object = 0
    bit_count = request.total_no_of_signal % 16
    last_object_address = request.first_object_address + quotient

    # Generate Excel Data
    table = []
    for i in range(0, request.total_no_of_signal):
        row = [
            i + 1,  # S/NO
            request.modbus_base_address + i,  # Modbus Address
            request.first_object_address + (i // 16),  # Block Address
            i % 16  # Object Bit Address
        ]
        table.append(row)

    df = pd.DataFrame(table, columns=["S/NO", "Modbus Address", "Block Address", "Object Bit Address"])
    
    # Save to memory    
    stream = io.BytesIO()
    with pd.ExcelWriter(stream, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    
    stream.seek(0)
    
    headers = {
        'Content-Disposition': 'attachment; filename="mydata.xlsx"',
        'X-Total-Object': str(total_object),
        'X-Bit-Count': str(bit_count),
        'X-Last-Object-Address': str(last_object_address)
    }

    return StreamingResponse(stream, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers=headers)

@app.post("/api/calculate-modbus")
async def calculate_modbus(request: CalculateModbusRequest):
    calculated_address = ((request.block_address - request.first_object_address) * 16) + request.modbus_base_address + request.object_bit_address
    return {"modbus_address": calculated_address}
