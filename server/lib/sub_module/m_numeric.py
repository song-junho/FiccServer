import pandas as pd
import numpy as np
from datetime import timedelta

import math

jdnexcel = 2415019
dd366 = 2.73224043715847e-3
dd365 = 2.73972602739726e-3
dd360 = 2.77777777777778e-3
daysinmonth = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

pi = 3.14159265358979
pi4 = 1.0 / math.pow(pi, 0.25)
rsq = 1.4142135623731


def lower_bound(arr, target):

    start, end = 0, len(arr)

    while start < end:
        mid = (start + end) // 2

        if target <= arr[mid]:
            end = mid
        else:
            start = mid + 1

    return start

def dateTomfjdn( yy, mm, dd):

    # 월말 일자가 초과된 경우 월말일자로 변경
    if dd > daysinmonth[mm-1]:

        # 윤년인 2월인 경우
        if (leapyear(yy)) and (mm == 2) and (dd == 29):
            dd = 29
        else:
            dd = daysinmonth[mm-1]

    return pd.Timestamp(year=yy, month=mm, day=dd)

def mfjdnTodate( jdn):

    yy = jdn.year
    mm = jdn.month
    dd = jdn.day

    return yy, mm, dd

def getyear( jdn):
    y, m, d = mfjdnTodate(jdn)
    return y

def getmonth( jdn):
    y, m, d = mfjdnTodate(jdn)
    return m

def getday( jdn):
    y, m, d = mfjdnTodate(jdn)
    return d

def weekdayseq( jdn):

    # 기존 로직의 인덱스가 1부터 시작하므로 +1

    return jdn.weekday() + 1


def leapyear( yy):
    if (yy % 400) == 0:
        return True
    elif (yy % 100) == 0:
        return False
    elif (yy % 4) == 0:
        return True
    else:
        return False


def incday( jdn, k):
    return jdn + timedelta(days=(1*k))


def incweek( jdn, k):
    return jdn + timedelta(days=(7*k))


def incmonth( jdn, k):
    y, m, d = mfjdnTodate(jdn)
    j = m + k

    if j > 0:
        if j % 12 == 0:
            m = 12
            y += (j // 12) - 1
        else:
            m = j % 12
            y += j // 12
    else:
        j = -j
        y -= (j // 12) + 1
        m = 12 - (j % 12)

    if m == 2:
        if d > 28:
            if leapyear(y):
                d = 29
            else:
                d = 28
        else:
            if d > daysinmonth[int(m - 1)]:
                d = daysinmonth[int(m - 1)]

    return dateTomfjdn(int(y), int(m), int(d))


def lastdayofmonth( jdn):
    y, m, d = mfjdnTodate(jdn)
    return dateTomfjdn(y, m, daysinmonth[m - 1])


def getinterval( startdate, enddate):
    y1, m1, d1 = mfjdnTodate(startdate)
    y2, m2, d2 = mfjdnTodate(enddate)

    if y1 == y2:
        if leapyear(y1):
            return (enddate - startdate).days * dd366
        else:
            return (enddate - startdate).days * dd365
    else:
        if leapyear(y1):
            dbltmp = (dateTomfjdn(y1 + 1, 1, 1) - startdate).days * dd366
        else:
            dbltmp = (dateTomfjdn(y1 + 1, 1, 1) - startdate).days * dd365

        if leapyear(y2):
            dbltmp += (enddate - dateTomfjdn(y2, 1, 1)).days * dd366
        else:
            dbltmp += (enddate - dateTomfjdn(y2, 1, 1)).days * dd365

        return dbltmp + (y2 - y1) - 1


def getcvg( startdate, enddate, dcb=1):

    # dcb: 0='1' 1=act/365(fixed), 2=act/act, 3=act/360, 4=30/360(Bond Basis), 5=30/360(Eurobond Basis), 6=30E/360(ISDA)

    if dcb == 0:
        return 1.0
    elif dcb == 1:
        return (enddate - startdate).days / 365.0
    elif dcb == 2:
        return getinterval(startdate, enddate)
    elif dcb == 3:
        return (enddate - startdate).days / 360.0
    else:
        y1, m1, d1 = mfjdnTodate(startdate)
        y2, m2, d2 = mfjdnTodate(enddate)

        if dcb == 4:
            if d1 == 31:
                d1 = 30
            if d1 == 30 and d2 == 31:
                d2 = 30
        elif dcb == 5:
            if d1 == 31:
                d1 = 30
            if d2 == 31:
                d2 = 30
        elif dcb == 6:
            if m1 == 2:
                if leapyear(y1):
                    if d1 == 29:
                        d1 = 30
                else:
                    if d1 == 28:
                        d1 = 30
            else:
                if d1 == 31:
                    d1 = 30

            if m2 == 2:
                if leapyear(y2):
                    if d2 == 29:
                        d2 = 30
                else:
                    if d2 == 28:
                        d2 = 30
            else:
                if d2 == 31:
                    d2 = 30

        return float(y2 - y1) + float((m2 - m1) / 12.0) + float((d2 - d1) / 360.0)


def isbizday( holidays, date1):
    try:
        if weekdayseq(date1) < 6:
            if (date1 == holidays).any(): #holidays 가 pandas.core.series.Series여야 함
                return False
            else:
                return True
        else:
            return False
    except:
        return False

def nextbizday( holidays, date1):
    j = weekdayseq(date1)
    if j < 5:
        date2 = date1 + timedelta(days=1)
    else:
        date2 = date1 + timedelta(days=8 - j)

    if isbizday(holidays, date2):
        return date2
    else:
        return nextbizday(holidays, date2)


def prevbizday( holidays, date1):
    j = weekdayseq(date1) % 7
    if j > 1:
        date2 = date1 - timedelta(days=1)
    else:
        date2 = date1 - timedelta(days=2 - j)
    if isbizday(holidays, date2):
        return date2
    else:
        return prevbizday(holidays, date2)


def incbizday( holidays, date1, k, flag=0):
    if flag == 0:
        return date1 + timedelta(days=k)
    else:
        date2 = date1
        if k > 0:
            for i in range(1, k + 1):
                date2 = nextbizday(holidays, date2)
        else:
            for i in range(k-1, -1, 1):
                date2 = prevbizday(holidays, date2)
        return date2


def bizdaybyconv(holidays, date1, conv):

    if conv == 0:
        return date1
    else:
        if isbizday(holidays, date1):
            return date1
        else:
            if conv == 1:
                return nextbizday(holidays, date1)
            elif conv == 2:
                date2 = nextbizday(holidays, date1)
                if getmonth(date1) == getmonth(date2):
                    return date2
                else:
                    return prevbizday(holidays, date1)
            elif conv == 3:
                return prevbizday(holidays, date1)
            elif conv == 4:
                date2 = prevbizday(holidays, date1)
                if getmonth(date2) == getmonth(date1):
                    return date2
                else:
                    return nextbizday(holidays, date1)
            else:
                return date1


def incweekbyconv( holidays, date1, k, conv):
    date2 = incweek(date1, k)

    if conv == 0:
        return date2
    else:
        return bizdaybyconv(holidays, date2, conv)


def incmonthbyconv( holidays, date1, k, conv):
    date2 = incmonth(date1, k)

    if conv == 0:
        return date2
    else:
        return bizdaybyconv(holidays, date2, conv)


def lastbizdayofmonth( holidays, date1, flag):
    date2 = lastdayofmonth(date1)

    if flag == 0:
        return date2
    else:
        return bizdaybyconv(holidays, date2, 3)


def lastbizdayofweek( holidays, date1, flag):

    # DATE 변환 확인 필요 (05.08), 우선 딱히 안쓰이는 보임 (05.08)
    date2 = date1  # 임시

    # date2 = DATE(date1 + 5 - weekdayseq(date1))

    if flag == 0:
        return date2
    else:
        return bizdaybyconv(holidays, date2, 3)


def isendofmonth(holidays, date1, flag):
    date2 = lastbizdayofmonth(holidays, date1, flag)

    if date1 == date2:
        return True
    else:
        return False


def bizdateseq(holidays, startdate, enddate, dateseq, flag, freq, startinc, endinc):

    j = 0

    if enddate >= startdate:

        dv = dateseq

        if startinc == 1:
            if flag == 0 or isbizday(holidays, startdate):
                j += 1
                dv[j - 1] = startdate

        datenew = incbizday(holidays, startdate, freq, flag)

        if freq == 0:
            while datenew < enddate:
                j += 1
                dv[j - 1] = datenew
                datenew = incbizday(holidays, datenew, 1, flag)
        else:
            while datenew < enddate:
                j += 1
                dv[j - 1] = datenew
                datenew = incbizday(holidays, datenew, freq, flag)

        if endinc == 1:
            if flag == 0 or isbizday(holidays, enddate):
                if startdate < enddate:
                    j += 1
                    dv[j - 1] = enddate

        return j

    else:
        return 0


def bizdaycount( holidays, startdate, enddate, flag, startinc, endinc):

    j = 0
    datenew = 0

    if flag == 0:
        j = int(enddate - startdate) - 1

        if startinc == 1:
            j += 1

        if endinc == 1:
            j += 1

        return j

    else:
        if startinc == 1 and isbizday(holidays, startdate):
            j += 1

        datenew = incbizday(holidays, startdate, 1, flag)
        while datenew <= enddate:
            j += 1
            datenew = incbizday(holidays, datenew, 1, flag)

        if endinc == 0 and isbizday(holidays, enddate):
            j -= 1

        return j


def accbizdateseq( holidays, startdate, enddate, dateseq, datewt, bizflag, frozendaycnt, freq, startinc,
                  endinc):

    dn = bizdateseq(holidays, startdate, incbizday(holidays, enddate, -frozendaycnt, 1), dateseq, 1, freq,
                         startinc, 1)

    if dn > 0:
        # 기존 C코드에서는 첫번째 인덱스 차이를 고려해 safearray를 사용했으나, python은 불필요

        wv = datewt.asarray()
        dv = dateseq.asarray()

        if bizflag == 1:

            wv[:dn - 1] = 1
            wv[dn - 1] = frozendaycnt + endinc
            rn = dn - 1 + wv[dn - 1]
        else:
            rn = 0
            for i in range(1, dn):
                wv[i - 1] = int(dv[i] - dv[i - 1])
                rn += wv[i - 1]

            wv[dn - 1] = int(enddate - dv[dn - 1]) + endinc
            rn += wv[dn - 1]

        return rn
    else:
        return 0


def isequal(x, y, tol=1.0e-15):
    if x >= y - tol and x <= y + tol:
        return True
    else:
        return False


def notequal(x, y, tol=1.0e-15):
    return not isequal(x, y, tol)


def isless(x, y, tol=1.0e-15):
    if x < y - tol:
        return True
    else:
        return False


def islesseq(x, y, tol=1.0e-15):
    if x <= y - tol:
        return True
    else:
        return False


def isgreater(x, y, tol=1.0e-15):
    if x > y + tol:
        return True
    else:
        return False


def isgreatereq(x, y, tol=1.0e-15):
    if x >= y + tol:
        return True
    else:
        return False


def dblmax(x, y):
    return max(x, y)


def dblmin(x, y):
    return min(x, y)


def lngmax(x, y):
    return max(x, y)


def lngmin(x, y):
    return min(x, y)


def dblswap(x, y):
    x, y = y, x


def lngswap(x, y):
    x, y = y, x

def expc(x):
    return math.exp(x)

def logc(x):
    return math.log(x)


def sqrtc(x):
    return math.pow(x, 0.5)


def acosc(x):
    return math.acos(x)


def asinc(x):
    return math.asin(x)


def atanc(x):
    return math.atan(x)


def coshc(x):
    return math.cosh(x)


def sinhc(x):
    return math.sinh(x)


def tanhc(x):
    return math.tanh(x)


def powc(x, y):
    return math.pow(x, y)


def exp5(x):
    if abs(x) < 0.34:
        return 1.0 + (1.0 + (0.5 + (0.1666655689 + (
                    0.04166631028e-1 + (0.008366405033e-2 + 0.01394676627e-2 * x) * x) * x) * x) * x) * x
    else:
        return math.exp(x)


def stdnormcdf(x):
    xabs = abs(x)
    if xabs > 37.0:
        cdf = 0
    else:
        exponential = math.exp(-0.5 * xabs * xabs)
        if xabs < 7.07106781186547:
            temp = 3.52624965998911E-02 * xabs + 0.700383064443688
            temp = temp * xabs + 6.37396220353165
            temp = temp * xabs + 33.912866078383
            temp = temp * xabs + 112.079291497871
            temp = temp * xabs + 221.213596169931
            temp = temp * xabs + 220.206867912376

            cdf = exponential * temp

            temp = 8.83883476483184E-02 * xabs + 1.75566716318264
            temp = temp * xabs + 16.064177579207
            temp = temp * xabs + 86.7807322029461
            temp = temp * xabs + 296.564248779674
            temp = temp * xabs + 637.333633378831
            temp = temp * xabs + 793.826512519948
            temp = temp * xabs + 440.413735824752

            cdf = cdf / temp
        else:
            temp = xabs + 0.65
            temp = xabs + 4.0 / temp
            temp = xabs + 3.0 / temp
            temp = xabs + 2.0 / temp
            temp = xabs + 1.0 / temp
            cdf = (exponential / temp) / 2.506628274631

    if x > 0:
        cdf = 1 - cdf
    return cdf


def stdnorminv(p):
    a1 = -39.69683028665376
    a2 = 220.9460984245205
    a3 = -275.9285104469687
    a4 = 138.3577518672690
    a5 = -30.66479806614716
    a6 = 2.506628277459239

    b1 = -54.47609879822406
    b2 = 161.5858368580409
    b3 = -155.6989798598866
    b4 = 66.80131188771972
    b5 = -13.28068155288572

    c1 = -0.007784894002430293
    c2 = -0.3223964580411365
    c3 = -2.400758277161838
    c4 = -2.549732539343734
    c5 = 4.374664141464968
    c6 = 2.938163982698783

    d1 = 0.007784695709041462
    d2 = 0.3224671290700398
    d3 = 2.445134137142996
    d4 = 3.754408661907416

    p_low = 0.02425
    p_high = 1.0 - p_low
    q, r, y = 0.0, 0.0, 0.0

    if p <= 0.0 or p >= 1.0:
        return 0.0
    else:
        if p < p_low:
            q = math.sqrt(-2.0 * math.log(p))
            y = (((((c1 * q + c2) * q + c3) * q + c4) * q + c5) * q + c6) / (
                        (((d1 * q + d2) * q + d3) * q + d4) * q + 1.0)

        elif p <= p_high:
            q = p - 0.5
            r = q * q
            y = (((((a1 * r + a2) * r + a3) * r + a4) * r + a5) * r + a6) * q / (
                        ((((b1 * r + b2) * r + b3) * r + b4) * r + b5) * r + 1.0)
        elif p < 1.0:
            q = math.sqrt(-2.0 * math.log(1.0 - p))
            y = -(((((c1 * q + c2) * q + c3) * q + c4) * q + c5) * q + c6) / (
                        (((d1 * q + d2) * q + d3) * q + d4) * q + 1.0)

        return y


def stdnormd(x, m, s):
    return 1.0 / (s * math.sqrt(2.0 * math.pi)) * math.exp(-0.5 * (x - m) * (x - m) / (s * s))


def binormcdfdw2(x, y, r):

    i = 0
    h1, h2, h3, h5, h6, h7, r1, r2, r3, rr, lh, h12, aa, ab = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

    v = [0.04691008, 0.23076534, 0.5, 0.76923466, 0.95308992]
    w = [0.018854042, 0.038088059, 0.0452707394, 0.038088059, 0.018854042]

    if x > 10:
        h1 = 10
    elif x < -10:
        h1 = -10
    else:
        h1 = x

    if y > 10:
        h2 = 10
    elif y < -10:
        h2 = -10
    else:
        h2 = y

    lh = 0
    h12 = 0.5 * (h1 * h1 + h2 * h2)

    if math.fabs(r) >= 0.7:
        r2 = 1.0 - r * r
        r3 = math.sqrt(r2)

        if r < 0:
            h2 = -h2

        h3 = h1 * h2
        h7 = math.exp(-0.5 * h3)

        if math.fabs(r) < 1.0:
            h6 = math.fabs(h1 - h2)
            h5 = 0.5 * h6 * h6
            h6 = h6 / r3
            aa = 0.5 - 0.125 * h3
            ab = 3.0 - 2.0 * aa * h5

            lh = 0.13298076 * h6 * ab * (1.0 - stdnormcdf(h6)) - math.exp(-h5 / r2) * (ab + aa * r2) * 0.053051647

            for i in range(5):
                r1 = r3 * v[i]
                rr = r1 * r1
                r2 = math.sqrt(1.0 - rr)

                lh = lh - w[i] * math.exp(-h5 / rr) * (math.exp(-h3 / (1.0 + r2)) / (r2 * h7) - 1.0 - aa * rr)

        if r >= 0:
            return lh * r3 * h7 + stdnormcdf(min(h1, h2))
        else:
            return stdnormcdf(h1) - lh * r3 * h7 - stdnormcdf(min(h1, h2))

    else:
        h3 = h1 * h2

        if r != 0.0:
            for i in range(5):
                r1 = r * v[i]
                r2 = 1.0 - r1 * r1
                lh = lh + w[i] * math.exp((r1 * h3 - h12) / r2) / math.sqrt(r2)

        return stdnormcdf(h1) * stdnormcdf(h2) + r * lh


def binormd(x, y, mx, my, sx, sy, rho):
    rho_ = 1 - rho * rho
    z = (x - mx) * (x - mx) / (sx * sx) - 2.0 * rho * (x - mx) * (y - my) / (sx * sy) + (y - my) * (y - my) / (sy * sy)
    return math.exp(-0.5 * z / rho_) / (2.0 * math.pi * sx * sy * math.sqrt(rho_))


def normcdf(x, mx, sx, flag):
    return stdnormcdf(float(flag) * (x - mx) / sx)


def normint_normdcdf(a, b, c, d, m, sig):
    a2 = a * sig
    b2 = a * m + b
    c2 = c * sig
    d2 = c * m + d
    return math.exp(b2 + 0.5 * a2 * a2) * stdnormcdf((a2 * c2 + d2) / math.sqrt(c2 * c2 + 1.0))


def normint(x, mx, sx, k, flag):
    m = mx + sx * sx * k
    xa = (x - m) / sx
    return math.exp(mx * k + 0.5 * sx * sx * k * k) * stdnormcdf(float(flag) * xa)


def normint_interval(xlo, xhi, mx, sx, k):
    m = mx + sx * sx * k
    xa = (xlo - m) / sx
    xb = (xhi - m) / sx
    return math.exp(mx * k + 0.5 * sx * sx * k * k) * (stdnormcdf(xb) - stdnormcdf(xa))


def gauleg(n, x, w):
    # x, w 자료구조(list)
    ## => Call By Reference

    tol1 = 1e-14
    m = (n + 1) // 2

    for i in range(1, m + 1):
        z = math.cos(math.pi * (i - 0.25) / (n + 0.5))

        while True:
            p1 = 1.0
            p2 = 0.0

            for j in range(1, n + 1):
                p3 = p2
                p2 = p1
                p1 = ((2.0 * j - 1.0) * z * p2 - (j - 1.0) * p3) / j

            pp = n * (z * p1 - p2) / (z * z - 1.0)
            z1 = z
            z = z1 - p1 / pp

            if abs(z - z1) <= tol1:
                break

        x[i - 1] = -z
        x[n - i] = z
        w[i - 1] = 2.0 / ((1.0 - z * z) * pp * pp)
        w[n - i] = w[i - 1]


def gauher(n, x, w):
    # x, w 자료구조(list)
    ## => Call By Reference

    tol1 = 1e-14
    m = (n + 1) // 2

    for i in range(1, m + 1):

        if i == 1:
            z = math.sqrt(2 * n + 1) - 1.85575 * math.pow(2 * n + 1, -0.16667)
        elif i == 2:
            z -= 1.14 * math.pow(n, 0.426) / z
        elif i == 3:
            z = 1.86 * z - 0.86 * x[0]
        elif i == 4:
            z = 1.91 * z - 0.91 * x[1]
        else:
            z = 2.0 * z - x[i - 3]

        while True:
            p1 = math.pi / 4
            p2 = 0.0

            for j in range(1, n + 1):
                p3 = p2
                p2 = p1
                p1 = z * math.sqrt(2.0 / j) * p2 - math.sqrt((j - 1.0) / j) * p3

            pp = math.sqrt(2.0 * n) * p2
            z1 = z
            z = z1 - p1 / pp

            if abs(z - z1) <= tol1:
                break

        x[i - 1] = z
        x[n - i] = -z
        w[i - 1] = 2.0 / (pp * pp)
        w[n - i] = w[i - 1]


def tridiagsolver(a, b, c, r, u, n):

    # a, b, c, r, u 자료구조(list)

    gam = [0.0] * n
    bet = b[0]

    if bet == 0:
        return -1

    u[0] = r[0] / bet

    for i in range(1, n):
        gam[i] = c[i - 1] / bet
        bet = b[i] - a[i] * gam[i]

        if bet == 0:
            return -1

        u[i] = (r[i] - a[i] * u[i - 1]) / bet

    for i in range(n - 2, -1, -1):
        u[i] = u[i] - gam[i + 1] * u[i + 1]

    return 1


def implicit(vold, vnew, a, b, c, klo, khi, lbc, ubc):
    # vold, vnew, a, b, c 자료구조(list)

    a2 = a[klo:khi + 1]
    b2 = b[klo:khi + 1]
    c2 = c[klo:khi + 1]
    gam = [0.0] * (khi + 1)

    vnew[klo:khi + 1] = vold[klo:khi + 1]

    if lbc == 0:
        b2[klo] += a2[klo] + a2[klo]
        c2[klo] -= a2[klo]
        a2[klo] = 0.0

    if ubc == 0:
        a2[khi] -= c2[khi]
        b2[khi] += c2[khi] + c2[khi]
        c2[khi] = 0.0

    if b2[klo] == 0:
        return -1

    gam[klo] = 1.0 / b2[klo]

    for i in range(klo + 1, khi + 1):
        gam[i] = 1.0 / (b2[i] - a2[i] * gam[i - 1] * c2[i - 1])

    vnew[klo] -= a2[klo] * vnew[klo - 1]
    vnew[khi] -= c2[khi] * vnew[khi + 1]

    for i in range(klo + 1, khi + 1):
        vnew[i] -= a2[i] * gam[i - 1] * vnew[i - 1]

    vnew[khi] *= gam[khi]

    for i in range(khi - 1, klo - 1, -1):
        vnew[i] = (vnew[i] - c2[i] * vnew[i + 1]) * gam[i]

    if lbc == 0:
        vnew[klo - 1] = vnew[klo] + vnew[klo] - vnew[klo + 1]

    if ubc == 0:
        vnew[khi + 1] = vnew[khi] + vnew[khi] - vnew[khi - 1]

    return 1


def crank(vold, vnew, a, b, c, klo, khi, lbc, ubc):

    # vold, vnew, a, b, c 자료구조(list)

    a2 = a[klo:khi + 1]
    b2 = b[klo:khi + 1]
    c2 = c[klo:khi + 1]
    gam = [0.0] * (khi + 1)

    vnew[klo:khi + 1] = vold[klo:khi + 1]

    if lbc == 0:
        b2[klo] += a2[klo] + a2[klo]
        c2[klo] -= a2[klo]
        a2[klo] = 0.0

    if ubc == 0:
        a2[khi] -= c2[khi]
        b2[khi] += c2[khi] + c2[khi]
        c2[khi] = 0.0

    if b2[klo] == 0:
        return -1

    gam[klo] = 1.0 / b2[klo]

    for i in range(klo + 1, khi + 1):
        gam[i] = 1.0 / (b2[i] - a2[i] * gam[i - 1] * c2[i - 1])

    for i in range(klo, khi + 1):
        vnew[i] = vold[i] + vold[i] - a[i] * vold[i - 1] - b[i] * vold[i] - c[i] * vold[i + 1]

    vnew[klo] -= a2[klo] * vnew[klo - 1]
    vnew[khi] -= c2[khi] * vnew[khi + 1]

    for i in range(klo + 1, khi + 1):
        vnew[i] -= a2[i] * gam[i - 1] * vnew[i - 1]

    vnew[khi] *= gam[khi]

    for i in range(khi - 1, klo - 1, -1):
        vnew[i] = (vnew[i] - c2[i] * vnew[i + 1]) * gam[i]

    if lbc == 0:
        vnew[klo - 1] = vnew[klo] + vnew[klo] - vnew[klo + 1]

    if ubc == 0:
        vnew[khi + 1] = vnew[khi] + vnew[khi] - vnew[khi - 1]

    return 1


def lod2dim(vold, vnew, mix, a1, b1, c1, a2, b2, c2, klo1, khi1, klo2, khi2, lbc1, ubc1, lbc2, ubc2):
    # vold, vnew, mix 자료구조(이중배열)
    # a1, b1, c1, a2, b2, c2 자료구조(리스트)

    khi1 += 1
    khi2 += 1

    a12 = a1[klo1:khi1 + 1].copy()
    b12 = b1[klo1:khi1 + 1].copy()
    c12 = c1[klo1:khi1 + 1].copy()
    gam1 = [0] * (khi1 + 1)

    a22 = a2[klo2:khi2 + 1].copy()
    b22 = b2[klo2:khi2 + 1].copy()
    c22 = c2[klo2:khi2 + 1].copy()
    gam2 = [0] * (khi2 + 1)

    vmid = [[0] * (khi2 + 2) for _ in range(khi1 + 2)]

    for i in range(klo1 - 1, khi1 + 2):
        for j in range(klo2 - 1, khi2 + 2):
            vmid[i][j] = vnew[i][j]

    if lbc1 == 1:
        for j in range(klo2, khi2 + 1):
            vmid[klo1 - 1][j] = vold[klo1 - 1][j] + a2[j] * (vnew[klo1 - 1][j - 1] - vold[klo1 - 1][j - 1]) + \
                                b2[j] * (vnew[klo1 - 1][j] - vold[klo1 - 1][j]) + c2[j] * (
                                            vnew[klo1 - 1][j + 1] - vold[klo1 - 1][j + 1])
    else:
        b12[klo1] += a12[klo1] + a12[klo1]
        c12[klo1] -= a12[klo1]
        a12[klo1] = 0

    if ubc1 == 1:
        for j in range(klo2, khi2 + 1):
            vmid[khi1 + 1][j] = vold[khi1 + 1][j] + a2[j] * (vnew[khi1 + 1][j - 1] - vold[khi1 + 1][j - 1]) + \
                                b2[j] * (vnew[khi1 + 1][j] - vold[khi1 + 1][j]) + c2[j] * (
                                            vnew[khi1 + 1][j + 1] - vold[khi1 + 1][j + 1])
    else:
        a12[khi1] -= c12[khi1]
        b12[khi1] += c12[khi1] + c12[khi1]
        c12[khi1] = 0

    if lbc2 == 0:
        b22[klo2] += a22[klo2] + a22[klo2]
        c22[klo2] -= a22[klo2]
        a22[klo2] = 0

    if ubc2 == 0:
        a22[khi2] -= c22[khi2]
        b22[khi2] += c22[khi2] + c22[khi2]
        c22[khi2] = 0

    if b12[klo1] == 0:
        return -1

    gam1[klo1] = 1.0 / b12[klo1]
    for i in range(klo1 + 1, khi1 + 1):
        gam1[i] = 1.0 / (b12[i] - a12[i] * c12[i - 1] * gam1[i - 1])

    if b22[klo2] == 0:
        return -1

    gam2[klo2] = 1.0 / b22[klo2]
    for i in range(klo2 + 1, khi2 + 1):
        gam2[i] = 1.0 / (b22[i] - a22[i] * c22[i - 1] * gam2[i - 1])

    for j in range(klo2, khi2 + 1):
        for i in range(klo1, khi1 + 1):
            vmid[i][j] = vold[i][j] + vold[i][j] - (
                        a22[j] * vold[i][j - 1] + b22[j] * vold[i][j] + c22[j] * vold[i][j + 1]) + \
                         mix[i][j] * (vold[i + 1][j + 1] - vold[i + 1][j - 1] - vold[i - 1][j + 1] + vold[i - 1][j - 1])

        vmid[klo1][j] -= a12[klo1] * vmid[klo1 - 1][j]
        vmid[khi1][j] -= c12[khi1] * vmid[khi1 + 1][j]

        for i in range(klo1 + 1, khi1 + 1):
            vmid[i][j] -= a12[i] * gam1[i - 1] * vmid[i - 1][j]

        vmid[khi1][j] *= gam1[khi1]
        for i in range(khi1 - 1, klo1 - 1, -1):
            vmid[i][j] = (vmid[i][j] - c12[i] * vmid[i + 1][j]) * gam1[i]

    for i in range(klo1, khi1 + 1):
        for j in range(klo2, khi2 + 1):
            vnew[i][j] = vmid[i][j] - vold[i][j] + a22[j] * vold[i][j - 1] + b22[j] * vold[i][j] + c22[j] * vold[i][
                j + 1]

        vnew[i][klo2] -= a22[klo2] * vnew[i][klo2 - 1]
        vnew[i][khi2] -= c22[khi2] * vnew[i][khi2 + 1]

        for j in range(klo2 + 1, khi2 + 1):
            vnew[i][j] -= a22[j] * gam2[j - 1] * vnew[i][j - 1]

        vnew[i][khi2] *= gam2[khi2]
        for j in range(khi2 - 1, klo2 - 1, -1):
            vnew[i][j] = (vnew[i][j] - c22[j] * vnew[i][j + 1]) * gam2[j]

    if lbc1 == 0:
        for j in range(klo2, khi2 + 1):
            vnew[klo1 - 1][j] = vnew[klo1][j] + vnew[klo1][j] - vnew[klo1 + 1][j]

    if ubc1 == 0:
        for j in range(klo2, khi2 + 1):
            vnew[khi1 + 1][j] = vnew[khi1][j] + vnew[khi1][j] - vnew[khi1 - 1][j]

    if lbc2 == 0:
        for i in range(klo1 - 1, khi1 + 2):
            vnew[i][klo2 - 1] = vnew[i][klo2] + vnew[i][klo2] - vnew[i][klo2 + 1]

    if ubc2 == 0:
        for i in range(klo1 - 1, khi1 + 2):
            vnew[i][khi2 + 1] = vnew[i][khi2] + vnew[i][khi2] - vnew[i][khi2 - 1]

    return 1

#### - 여기까지 검토 완료 , 2023-06-20 SJH

def lineintSTL(x, y, xa, nlo, nhi):

    np.array([0,1]).flags.writable = False

    lb = x.GetLBound(1)

    xv = x.copy()
    yv = y.copy()

    if xa <= xv[nlo - lb]:
        tmp = yv[nlo - lb]
    elif xa >= xv[nhi - lb]:
        tmp = yv[nhi - lb]
    else:
        p = np.searchsorted(xv[nlo - lb:nhi - lb + 1], xa)
        n = nlo + p

        if n > nhi:
            n = nhi
            tmp = yv[n]
        else:
            if xv[n] > xa:
                n -= 1
            h = (xa - xv[n]) / (xv[n + 1] - xv[n])
            tmp = h * yv[n + 1] + (1. - h) * yv[n]

    return tmp

def dblsortSTL(x, y, nlo, nhi, uniqflag):
    lb = x.GetLBound(1)
    xv = x.copy()
    yv = y.copy()

    yv[nlo - lb:nhi - lb + 1] = np.sort(yv[nlo - lb:nhi - lb + 1])


    if uniqflag == 1:
        _, unique_indices = np.unique(yv[nlo - lb:nhi - lb + 1], return_index=True)
        cnt = len(unique_indices)

        psabound = x.GetArrayBound(1)
        psabound[0].cElements = cnt

def dblsortsyncSTL(x, y, nlo, nhi):

    lb = x.GetLBound(1)

    xv = x.copy()
    yv = y.copy()

    xv2 = xv[nlo - lb:nhi - lb + 1].copy()
    yv2 = yv[nlo - lb:nhi - lb + 1].copy()

    xv[nlo - lb:nhi - lb + 1].sort()

    for i in range(nlo, nhi + 1):
        p = np.where(xv2 == xv[i - lb])
        n = p[0][0]

        yv[i - lb] = yv2[n]


def setunionSTL(x, y, z, nlo1, nhi1, nlo2, nhi2):
    lb1 = x.GetLBound(1)
    lb2 = y.GetLBound(1)

    xv = x.copy()
    yv = y.copy()

    xv2 = np.empty(nhi1 - nlo1 + nhi2 - nlo2 + 2)
    p = np.union1d(xv[nlo1 - lb1:nhi1 - lb1 + 1], yv[nlo2 - lb2:nhi2 - lb2 + 1])
    cnt = p.shape[0]

    psabound = (1,)
    psabound[0].lLbound = 1
    psabound[0].cElements = cnt
    lresult = z.Redim(psabound)

    zv = z.copy()
    np.copyto(zv, xv2[:cnt])


def lineint(list_cvg, list_rate, t_cvg):
    """
    t_cvg 에 해당 되는 rate 생성
    ( * 기 instruments 에 존재 하지 않는 값을 생성 하는 함수)
    :param list_cvg: instruments 의 cvg
    :param list_rate: instruments 의 cvg
    :param t_cvg: 목표 CVG
    :return: t_rate
    """

    # 타깃 cvg 앞,뒤 cvg 초기화
    l_cvg = list(filter(lambda x: x <= t_cvg, list_cvg))[-1]
    u_cvg = list(filter(lambda x: x >= t_cvg, list_cvg))[0]

    # 타깃 cvg 앞,뒤 rate 초기화
    l_rate = list_rate[list_cvg.index(l_cvg)]
    u_rate = list_rate[list_cvg.index(u_cvg)]

    # rate 연산
    t_rate = (l_rate * (t_cvg - l_cvg) + u_rate * (u_cvg - t_cvg)) / (u_cvg - l_cvg)

    return t_rate

def dblfind(x, xa):
    # tset(특정 시점에 해당 되는 year fraction 값)이 해당 되는 dcf 적용 구간 , 2023-06-21 sjh
    return lower_bound(x, xa)

def datefind(x, xa):
    # tset(특정 시점에 해당 되는 year fraction 값)이 해당 되는 dcf 적용 구간 , 2023-06-21 sjh
    return lower_bound(x, xa)

def dblsearch(x, xa):
    # tset(특정 시점에 해당 되는 year fraction 값)이 해당 되는 dcf 적용 구간 , 2023-06-21 sjh
    return lower_bound(x, xa)


def datesearch(x, xa):

    # tset(특정 시점에 해당 되는 year fraction 값)이 해당 되는 dcf 적용 구간 , 2023-06-21 sjh
    return lower_bound(x, xa)


def lngsearch(x, xa):

    # tset(특정 시점에 해당 되는 year fraction 값)이 해당 되는 dcf 적용 구간 , 2023-06-21 sjh
    return lower_bound(x, xa)
#
# def setunion(x, y, z):
#     lb1 = x.GetLBound(1)
#     lb2 = y.GetLBound(1)
#
#     if lb1 != -1 and lb2 != -1:
#         ub1 = x.GetUBound(1)
#         ub2 = y.GetUBound(1)
#         lb3 = z.GetLBound(1)
#
#         if lb3 == -1:
#             psabound = win32com.client.pythoncom.SafeArrayBound(1)
#             psabound.lLbound = 1
#             psabound.cElements = ub1 - lb1 + 1
#             z = win32com.client.pythoncom.SafeArray(win32com.client.pythoncom.VT_R8, 1, psabound)
#
#         setunionSTL(x, y, z, lb1, ub1, lb2, ub2)
#
#
# def arraybump(x, y, k, dx, method):
#     lb1 = x.GetLBound(1)
#
#     if lb1 != -1:
#         ub1 = x.GetUBound(1)
#         lb2 = y.GetLBound(1)
#         psabound = win32com.client.pythoncom.SafeArrayBound(1)
#         psabound.lLbound = lb1
#         psabound.cElements = ub1 - lb1 + 1
#
#         if lb2 == -1:
#             y = win32com.client.pythoncom.SafeArray(win32com.client.pythoncom.VT_R8, 1, psabound)
#         else:
#             y.Redim(psabound)
#
#
#
#         xv = x.copy()
#         yv = y.copy()
#         yv[:] = xv[:]
#
#         if k > ub1:
#             if method == 0:
#                 for i in range(lb1, ub1 + 1):
#                     yv[i - lb1] += dx
#             else:
#                 for i in range(lb1, ub1 + 1):
#                     yv[i - lb1] *= (1.0 + dx)
#         elif k >= lb1:
#             if method == 0:
#                 yv[k - lb1] += dx
#             else:
#                 yv[k - lb1] *= (1.0 + dx)

#
# def trimxgen(px, dx, dt, a, b, alpha, beta, source, ldiag, diag, udiag, klo, khi, dim, theta):
#
#     lb1 = px.GetLBound(1)
#     sigma, mu = 0.0, 0.0
#
#     psabound = win32com.client.pythoncom.SafeArrayBound(1)
#     psabound.lLbound = lb1
#     psabound.cElements = px.GetUBound(1) - lb1 + 1
#
#     if lb1 == -1:
#         ldiag = win32com.client.pythoncom.SafeArray(win32com.client.pythoncom.VT_R8, 1, psabound)
#         diag = win32com.client.pythoncom.SafeArray(win32com.client.pythoncom.VT_R8, 1, psabound)
#         udiag = win32com.client.pythoncom.SafeArray(win32com.client.pythoncom.VT_R8, 1, psabound)
#     else:
#         ldiag.Redim(psabound)
#         diag.Redim(psabound)
#         udiag.Redim(psabound)
#
#     pxv = px.copy()
#     dxv = dx.copy()
#     alphav = alpha.copy()
#     sourcev = source.copy()
#     ldiagv = ldiag.copy()
#     diagv = diag.copy()
#     udiagv = udiag.copy()
#
#     for i in range(klo - lb1, khi - lb1 + 1):
#         sigma = dt * theta * alphav[i] * alphav[i] * pow(pxv[i], beta + beta)
#         mu = dt * theta * (a * pxv[i] + b)
#
#         ldiagv[i] = (-sigma + mu * dxv[i]) / (dxv[i - 1] * (dxv[i - 1] + dxv[i]))
#         diagv[i] = 1. - theta * dt * sourcev[i] / dim + (sigma + mu * (dxv[i - 1] - dxv[i])) / (dxv[i - 1] * dxv[i])
#         udiagv[i] = (-sigma - mu * dxv[i - 1]) / (dxv[i] * (dxv[i - 1] + dxv[i]))
#
# def tenornmtodays(tenornm):
#
#     pass
