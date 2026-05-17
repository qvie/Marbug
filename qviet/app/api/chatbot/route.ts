import { NextRequest, NextResponse } from 'next/server';

const BACKEND_URL = process.env.BACKEND_URL || 'http://localhost:8000';

export const dynamic = 'force-dynamic';

export async function POST(req: NextRequest) {
    try {
        const body = await req.json();
        const { question, session_id, cluster_count } = body;

        if (!question) {
            return NextResponse.json({ error: 'Missing question' }, { status: 400 });
        }

        const res = await fetch(`${BACKEND_URL}/api/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question, session_id: session_id || null, cluster_count: cluster_count || null }),
        });

        const data = await res.json();

        if (!res.ok) {
            return NextResponse.json({ error: data.detail || 'Lỗi chatbot' }, { status: res.status });
        }

        return NextResponse.json(data);
    } catch (error: any) {
        return NextResponse.json(
            { error: `Không thể kết nối Python server: ${error.message}. Hãy chạy: python server.py` },
            { status: 503 }
        );
    }
}
