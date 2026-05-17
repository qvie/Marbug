import { NextRequest, NextResponse } from 'next/server';

const BACKEND_URL = process.env.BACKEND_URL || 'http://localhost:8000';

export const dynamic = 'force-dynamic';

export async function POST(req: NextRequest) {
    try {
        const formData = await req.formData();
        
        // Forward the formData directly to FastAPI
        const res = await fetch(`${BACKEND_URL}/api/pipeline`, {
            method: 'POST',
            body: formData,
        });

        const data = await res.json();

        if (!res.ok) {
            return NextResponse.json({ error: data.detail || 'Lỗi backend' }, { status: res.status });
        }

        return NextResponse.json({ success: true, data });
    } catch (error: any) {
        return NextResponse.json(
            { error: `Không thể kết nối Python server: ${error.message}. Hãy chạy: python server.py` },
            { status: 503 }
        );
    }
}
