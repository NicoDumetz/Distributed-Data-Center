// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : router.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { createBrowserRouter } from "react-router-dom";

import { AppLayout } from "~/layouts/App";
import { RequireAdmin, RequireAuth } from "~/layouts/Guards";
import Accounts from "~/view/Accounts";
import Architecture from "~/view/Architecture";
import ArticleDetail from "~/view/ArticleDetail";
import Articles from "~/view/Articles";
import Cluster from "~/view/Cluster";
import Dashboard from "~/view/Dashboard";
import Distribution from "~/view/Distribution";
import Login from "~/view/Login";
import Migration from "~/view/Migration";
import Monitoring from "~/view/Monitoring";
import NotFound from "~/view/NotFound";
import Popularity from "~/view/Popularity";
import Reads from "~/view/Reads";
import UserDetail from "~/view/UserDetail";
import Users from "~/view/Users";

export const router = createBrowserRouter([
  { path: "/login", element: <Login /> },
  {
    element: <RequireAuth />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <Dashboard /> },
          { path: "users", element: <Users /> },
          { path: "users/:uid", element: <UserDetail /> },
          { path: "articles", element: <Articles /> },
          { path: "articles/:aid", element: <ArticleDetail /> },
          { path: "reads", element: <Reads /> },
          { path: "popularity", element: <Popularity /> },
          { path: "distribution", element: <Distribution /> },
          { path: "architecture", element: <Architecture /> },
          {
            element: <RequireAdmin />,
            children: [
              { path: "monitoring", element: <Monitoring /> },
              { path: "cluster", element: <Cluster /> },
              { path: "migration", element: <Migration /> },
              { path: "accounts", element: <Accounts /> },
            ],
          },
          { path: "*", element: <NotFound /> },
        ],
      },
    ],
  },
]);
