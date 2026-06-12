// 'use server'

// import axios, { AxiosError } from 'axios'
// import { cookies } from 'next/headers'
// import { APIHost, APIKey, EngineConsentAPIKey, OSHost } from '@utils/environment'

// const headers = {
//   'Content-Type': 'application/json',
//   'X-Content-Type-Options': 'nosniff',
//   'X-XSS-Protection': '1; mode=block',
//   'Strict-Transport-Security': 'max-age=31536000; includeSubDomains; preload',
//   'X-Frame-Options': 'SAMEORIGIN',
//   APIKey: APIKey,
// }

// const satellite = axios.create({
//   baseURL: `${APIHost}/`,
//   timeout: 300000,
//   headers,
// })

// const consentSatellite = axios.create({
//   baseURL: `${APIHost}/`,
//   timeout: 300000,
//   headers: {
//     ...headers,
//     APIKey: EngineConsentAPIKey,
//   },
// })

// const OSSatellite = axios.create({
//   baseURL: `${OSHost}/`,
//   timeout: 300000,
//   headers: {
//     ...headers,
//     APIKey: undefined,
//   },
// })

// // Add a time out
// satellite.defaults.timeout = 300000
// // Add a request interceptor
// satellite.interceptors.request.use(
//   config => {
//     return config
//   },
//   error => {
//     return Promise.reject(error)
//   }
// )

// satellite.interceptors.request.use(function (config) {
//   return config
// })

// // Add a response interceptor
// satellite.interceptors.response.use(
//   response => {
//     return response.data
//   },
//   (error: Error | AxiosError) => {
//     return Promise.reject(error as AxiosError)
//   }
// )

// OSSatellite.interceptors.response.use(
//   response => {
//     return response
//   },
//   (error: Error | AxiosError) => {
//     return Promise.reject(error as AxiosError)
//   }
// )

// export const postWrapper = async (
//   url: string,
//   payload: any,
//   useEngineConsent?: boolean,
//   useOS?: boolean,
//   useFormData?: boolean
// ) => {
//   const cookieStore = await cookies()
//   const token = cookieStore.get('TOKEN')?.value ?? ''
//   const user = cookieStore.get('USER')?.value ?? 'anonymous'

//   const authHeaders = {
//     token,
//     user,
//   }

//   if (useEngineConsent) {
//     // Engine Consent Satellite
//     // Engine consent api has a different API Key and response body
//     try {
//       const response = await consentSatellite.post(url, payload, { headers: authHeaders }).then((res: any) => res)
//       if (response.data.OUT_STAT === 'F') {
//         return { res: 'error', response: response.data }
//       }
//       return { res: 'success', response: response.data }
//     } catch (error: any) {
//       return { res: 'error', error }
//     }
//   }
//   if (useOS) {
//     // OS Satellite
//     // OS api has a different API Key and response body
//     try {
//       const response = await OSSatellite.post(url, payload, { headers: authHeaders }).then((res: any) => res)
//       if (response.data.OUT_STAT === 'F') {
//         return { res: 'error', response: response.data }
//       }
//       return { res: 'success', response: response.data }
//     } catch (error: any) {
//       return { res: 'error', error }
//     }
//   }

//   if (useFormData) {
//     try {
//       const response = await satellite
//         .post(url, payload, {
//           headers: {
//             ...authHeaders,
//             'Content-Type': 'multipart/form-data',
//           },
//         })
//         .then((res: any) => {
//           return res
//         })

//       if (response.OUT_STAT === 'F') {
//         return { res: 'error', response }
//       }
//       return { res: 'success', response }
//     } catch (error: any) {
//       return { res: 'error', error }
//     }
//   }

//   // Default Satelite
//   try {
//     const response = await satellite.post(url, payload, { headers: authHeaders }).then((res: any) => res)
//     if (response.OUT_STAT === 'F') {
//       return { res: 'error', response }
//     }
//     return { res: 'success', response }
//   } catch (error: any) {
//     return { res: 'error', error }
//   }
// }

// export default satellite
