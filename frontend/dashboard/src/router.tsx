import { createBrowserRouter, type RouteObject } from 'react-router'

import { ForgotPasswordPage } from '@/features/auth/forgot-password-page'
import { RequireAuth, RequirePlatformStaff, RequireTenant } from '@/features/auth/guards'
import { LoginPage } from '@/features/auth/login-page'
import { ResetPasswordPage } from '@/features/auth/reset-password-page'
import { SelectIspPage } from '@/features/auth/select-isp-page'
import { BrandingPage } from '@/features/platform/branding-page'
import { AppLayout } from '@/features/shell/app-layout'
import { HomePage } from '@/features/shell/home-page'
import { ispNav, settingsNav } from '@/features/shell/nav'
import { NotFoundPage, PlaceholderPage } from '@/features/shell/placeholder-page'

export const routes: RouteObject[] = [
  { path: '/login', element: <LoginPage /> },
  { path: '/forgot-password', element: <ForgotPasswordPage /> },
  { path: '/reset-password', element: <ResetPasswordPage /> },
  {
    element: <RequireAuth />,
    children: [
      { path: '/select-isp', element: <SelectIspPage /> },
      {
        element: <AppLayout />,
        children: [
          {
            element: <RequireTenant />,
            children: [
              { index: true, element: <HomePage /> },
              ...[...ispNav.slice(1), settingsNav].map((item) => ({
                path: item.to,
                element: <PlaceholderPage item={item} />,
              })),
            ],
          },
          {
            element: <RequirePlatformStaff />,
            children: [{ path: '/platform/branding', element: <BrandingPage /> }],
          },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]

export const createRouter = () => createBrowserRouter(routes)
