"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import type { User } from "@/lib/types";
export function AuthGate({children}:{children:(user:User)=>React.ReactNode}) { const router=useRouter(); const [user,setUser]=useState<User|null>(null); const [ready,setReady]=useState(false);
  useEffect(()=>{const raw=localStorage.getItem("user");if(raw){try{setUser(JSON.parse(raw))}catch{localStorage.removeItem("user");localStorage.removeItem("access_token")}}setReady(true)},[]);
  useEffect(()=>{if(ready&&!user)router.replace("/login")},[ready,user,router]);
  if(!ready||!user)return <div className="shell-card p-8 text-sm text-slate-500">Đang xác thực phiên làm việc...</div>;
  return <>{children(user)}</>;
}
