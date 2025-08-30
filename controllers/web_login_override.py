from odoo import http
from odoo.http import request
from werkzeug.exceptions import BadRequest


class WebLoginLogger(http.Controller):

    def _log_action(self, user_id, action):
        """Helper to log login/logout actions."""
        try:
            request.env['user.auth.log'].sudo().create({
                'user_id': user_id,
                'action': action,
                'ip_address': request.httprequest.remote_addr,
            })
        except Exception:
            pass

    @http.route('/web/login', type='http', auth='public', website=True, csrf=True, methods=['GET', 'POST'])
    def web_login(self, redirect=None, **kw):
        """Log logins from both backend and portal."""
        if request.httprequest.method == 'POST':
            login = kw.get('login')
            password = kw.get('password')
            try:
                uid = request.session.authenticate(request.db, login, password)
                if uid:
                    self._log_action(uid, 'login')
                    return request.redirect(redirect or '/web')
                else:
                    error = "Invalid credentials"
            except BadRequest as e:
                if 'invalid CSRF token' in str(e):
                    request.session.logout(keep_db=True)
                    try:
                        uid = request.session.authenticate(request.db, login, password)
                        if uid:
                            self._log_action(uid, 'login')
                            return request.redirect(redirect or '/web')
                        else:
                            error = "Invalid credentials"
                    except Exception:
                        error = "Invalid credentials"
                else:
                    raise
            except Exception:
                error = "Invalid credentials"
            return request.render('web.login', {'error': error, 'redirect': redirect})

        return request.render('web.login', {'redirect': redirect})

    @http.route('/web/session/logout', type='http', auth='user')
    def backend_logout(self, redirect='/web/login'):
        """Logs logout from backend."""
        if request.env.user and request.env.user.id:
            self._log_action(request.env.user.id, 'logout')
        request.session.logout(keep_db=True)
        return request.redirect(redirect)

    @http.route('/my/logout', type='http', auth='user')
    def portal_logout(self, redirect='/web/login'):
        """Logs logout from portal."""
        if request.env.user and request.env.user.id:
            self._log_action(request.env.user.id, 'logout')
        request.session.logout(keep_db=True)
        return request.redirect(redirect)
