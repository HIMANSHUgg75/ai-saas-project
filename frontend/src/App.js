import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import "@/App.css";

import { AuthProvider } from "@/context/AuthContext";
import { TraceProvider } from "@/context/TraceContext";
import ProtectedRoute from "@/components/ProtectedRoute";

import Login from "@/pages/Login";
import Register from "@/pages/Register";
import Dashboard from "@/pages/Dashboard";
import Banking from "@/pages/Banking";
import SystemHealth from "@/pages/SystemHealth";
import Concepts from "@/pages/Concepts";
import CodeWalkthrough from "@/pages/CodeWalkthrough";

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <TraceProvider>
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/dashboard"   element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
            <Route path="/banking"     element={<ProtectedRoute><Banking /></ProtectedRoute>} />
            <Route path="/system"      element={<ProtectedRoute><SystemHealth /></ProtectedRoute>} />
            <Route path="/concepts"    element={<ProtectedRoute><Concepts /></ProtectedRoute>} />
            <Route path="/walkthrough" element={<ProtectedRoute><CodeWalkthrough /></ProtectedRoute>} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </TraceProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
